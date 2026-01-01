function models = model_aggregation(uncertainties, model_defs, options)
%MODEL_AGGREGATION  Build model zonotopes via exact generator stacking (NO reduction).
%   models = MODEL_AGGREGATION(uncertainties, model_defs)
%   models = MODEL_AGGREGATION(uncertainties, model_defs, options)
%
% THEORETICAL ALIGNMENT:
%   This function performs EXACT Cartesian-product aggregation with no
%   reduction applied during the stacking phase.  The sets produced are
%   the exact Minkowski-sum embeddings of the individual uncertainty sets,
%   so the exact-intersection assumption in the soundness theorem holds
%   without qualification.
%
%   For a performance-optimised variant that applies Girard reduction during
%   stacking (introduces set over-approximation), use model_aggregation_reduce().
%
% SEMANTICS (per paper definition):
%   Model aggregation consists of TWO phases:
%
%   (1) GENERATOR STACKING (Cartesian Product of Parameter Spaces):
%       Xi_M_l := prod_{u_i in U_l} [-1,1]^{p_i}
%       Operation: Z_M_l = {c + [G_1 | ... | G_n][xi_1; ...; xi_n]}
%       Result: exact set, no over-approximation.
%
%   (2) OPTIONAL CONSISTENCY ENFORCEMENT (Intersection):
%       Z_M_l^{safe} = Z_M_l cap Z_constraint  (within-model)
%       Z_MMR = intersect_l Z_M_l               (multi-model)
%
% INPUTS
%   uncertainties : either
%       (A) cell array {U1, U2, ...} of conZonotope, or
%       (B) struct array with fields: .name (char/string), .Z (conZonotope)
%   model_defs    : either
%       (A) cell array of index vectors, e.g. { [1], [1 2], [2 3 4], [4] }
%       (B) struct array with fields: .name (char/string), .uses (indices or names)
%   options       : (optional) struct with fields:
%       .checkEmpty         - Check for empty intersection (default: true)
%       .verbose            - Display progress messages (default: false)
%       .enforceConsistency - Apply MMR consistency after building (default: false)
%       .consistencyMode    - 'none' | 'within_model' | 'mmr' | 'both' (default: 'none')
%       .constraintFn       - @(k) returning constraint set for model k
%
% OUTPUT
%   models : struct array with fields
%       .name        - Model name (string)
%       .Z           - Model uncertainty set (conPolyZono) after stacking
%       .uses_idx    - Indices of uncertainties used
%       .uses_names  - Names of uncertainties used
%
% EXAMPLES
%   % Example 1: Generator stacking (Cartesian product of parameter spaces)
%   E = eye(2); A = []; b = []; EC = [];
%   U1 = conPolyZono([300;25], [5 0; 0 0], E, A, b, EC);    % Affects d_req
%   U2 = conPolyZono([300;25], [0 0; 0 3], E, A, b, EC);    % Affects r_i
%   uncertainties = {U1, U2};
%   model_defs = {[1 2]};  % Model uses both U1 and U2
%   models = model_aggregation(uncertainties, model_defs);
%   % models(1).Z has 4 generators (2+2) via Cartesian product stacking
%
%   % Example 2: With consistency enforcement (intersection applied)
%   options.enforceConsistency = true;
%   options.consistencyMode = 'mmr';
%   models = model_aggregation(uncertainties, model_defs, options);
%   % First stacks generators, then applies Z_MMR = ⋂_l Z_M_l
%
%   % Example 3: Named uncertainties
%   uncertainties(1) = struct('name', 'CAD_estimate', 'Z', U1);
%   uncertainties(2) = struct('name', 'Test_measurement', 'Z', U2);
%   model_defs(1) = struct('name', 'M1', 'uses', [1]);
%   model_defs(2) = struct('name', 'M2', 'uses', {'CAD_estimate','Test_measurement'});
%   models = model_aggregation(uncertainties, model_defs);
%
% IMPORTANT NOTES:
%   - All uncertainties must share the same state dimension (verified)
%   - All uncertainties for a model MUST have same center (required by stacking)
%   - Phase 1 (stacking): ALWAYS performed - constructs Cartesian product
%   - Phase 2 (intersection): OPTIONAL - set enforceConsistency = true
%   - Aggregation = STACKING: Z_M_l = stack([G_1 | ... | G_n])
%   - enforce_consistency() applies intersection: Z_MMR = ⋂_l Z_M_l
%
% SEE ALSO
%   stack_independent_cPZ, enforce_consistency
%
% PAPER REFERENCE:
%   CPS Uncertainty Propagation Framework
%   Model aggregation via intersection (consistency under uncertainty)

    % Parse options
    if nargin < 3, options = struct(); end
    checkEmpty         = getOption(options, 'checkEmpty', true);     %#ok<NASGU>
    verbose            = getOption(options, 'verbose', false);
    enforceConsistency = getOption(options, 'enforceConsistency', false);
    consistencyMode    = getOption(options, 'consistencyMode', 'none');
    constraintFn       = getOption(options, 'constraintFn', []);

    % -------- Normalize uncertainties to {names, Zlist} --------
    [U_names, U_list] = normalize_uncertainties(uncertainties);
    assert(~isempty(U_list), 'No uncertainties provided.');

    if verbose
        fprintf('📦 Loaded %d uncertainties: %s\n', numel(U_list), strjoin(U_names, ', '));
    end

    % -------- Basic validation: types and dimensions --------
    n = size(U_list{1}.c,1);
    for i = 1:numel(U_list)
        Zi = U_list{i};
        assert(isa(Zi,'conZonotope') || isa(Zi,'conPolyZono'), ...
            'All uncertainties must be conZonotope (got %s).', class(Zi));
        assert(size(Zi.c,1)==n, 'All uncertainties must share the same state dimension.');
        if size(Zi.A, 1) == 0, assert(isempty(Zi.b), 'If A has no rows, b must be empty.'); end % OD2b B4: rows, not isempty
    end

    % -------- Normalize model definitions to {names, uses_idx} --------
    [M_names, M_uses_idx] = normalize_models(model_defs, U_names);

    if verbose
        fprintf('🔧 Building %d models...\n', numel(M_names));
    end

    % -------- Build models via generator stacking (Cartesian product) --------
    % PAPER SEMANTICS: Phase 1 - Aggregation (embedding)
    % Constructs joint parameter space Ξ_M_l = ∏_{u_i ∈ U_l} [-1,1]^{p_i}
    % by concatenating generators (Cartesian product/stacking).
    % This realizes the ξ-product: independent parameter combinations.
    models = repmat(struct('name','', 'Z',[], 'uses_idx',[], 'uses_names',[]), numel(M_names), 1);
    for k = 1:numel(M_names)
        idx = M_uses_idx{k};
        assert(~isempty(idx), 'Model "%s" has empty .uses.', M_names{k});
        
        if verbose
            fprintf('  Building "%s" from uncertainties: %s\n', ...
                M_names{k}, strjoin(U_names(idx), ', '));
        end
        
        % Start with first uncertainty
        Zk = U_list{idx(1)};

        % Exact Cartesian-product stacking — no reduction applied.
        for j = 2:numel(idx)
            if verbose
                fprintf('    Stacking generators from %s...\n', U_names{idx(j)});
            end
            Zk = stack_independent_cPZ(Zk, U_list{idx(j)}, false);
            if verbose
                fprintf('    Stacked (total generators: %d)\n', size(Zk.G, 2));
            end
        end

        if verbose && numel(idx) > 1
            fprintf('    Aggregated %d uncertainties via exact stacking.\n', numel(idx));
        end
        
        models(k).name        = M_names{k};
        models(k).Z           = Zk;
        models(k).uses_idx    = idx(:)';
        models(k).uses_names  = U_names(idx);

        % Carry the factor ids in the SAME order the generators were stacked
        % above, so gen_ids(j) labels column j of models(k).Z.G. Stacking is in
        % idx order, so concatenation in idx order is the matching labelling.
        % A model that aggregates a factor another model also holds keeps that
        % factor's id, which is what lets a later stack recognise the sharing
        % instead of duplicating the column.
        gid = zeros(1, 0);
        have_ids = isstruct(uncertainties) && isfield(uncertainties, 'gen_ids');
        if have_ids
            for j = 1:numel(idx)
                gid = [gid, uncertainties(idx(j)).gen_ids(:)']; %#ok<AGROW>
            end
            if numel(gid) ~= size(Zk.G, 2)
                error('model_aggregation:IdWidth', ...
                    ['Model "%s": %d factor ids for %d stacked generator ' ...
                     'columns. The id vector labels the columns of G; a ' ...
                     'mismatch means the stacking order and the id order ' ...
                     'have diverged, which is silent unless checked here.'], ...
                    M_names{k}, numel(gid), size(Zk.G, 2));
            end
        end
        models(k).gen_ids = gid;
    end
    
    if verbose
        fprintf('✅ Successfully built %d models via generator stacking (Cartesian product)\n', numel(models));
    end

    
    % -------- Phase 2: Optional Consistency Enforcement (Intersection) --------
    % PAPER SEMANTICS: Apply intersection to eliminate inconsistent combinations
    % This is where intersection happens - AFTER stacking generators.
    % - 'within_model': intersect each model with its constraint set
    % - 'mmr': compute Z_MMR = ⋂_l Z_M_l (multi-model consistency)
    % - 'both': apply both within-model and MMR sequentially
    if enforceConsistency
        if verbose
            fprintf('🔒 Applying consistency enforcement (mode: %s)...\n', consistencyMode);
        end
        
        switch lower(consistencyMode)
            case 'within_model'
                % Intersect each model with per-model constraints
                assert(~isempty(constraintFn), ...
                    'within_model mode requires options.constraintFn');
                models = enforce_consistency(models, 'within_model', constraintFn);
                
                if verbose
                    fprintf('  ✓ Applied within-model constraints\n');
                end
                
            case 'mmr'
                % Compute MMR and update all models with consistent set
                [~, models] = enforce_consistency(models, 'mmr');
                
                if verbose
                    fprintf('  ✓ Computed MMR and updated all models\n');
                end
                
            case 'both'
                % First apply within-model, then MMR
                assert(~isempty(constraintFn), ...
                    'both mode requires options.constraintFn for within_model step');
                
                models = enforce_consistency(models, 'within_model', constraintFn);
                if verbose
                    fprintf('  ✓ Applied within-model constraints\n');
                end
                
                [~, models] = enforce_consistency(models, 'mmr');
                if verbose
                    fprintf('  ✓ Computed MMR and updated all models\n');
                end
                
            case 'none'
                % No consistency enforcement (should not reach here)
                warning('consistencyMode=none but enforceConsistency=true. Skipping consistency.');
                
            otherwise
                error('Unknown consistencyMode "%s". Use: none, within_model, mmr, both', ...
                    consistencyMode);
        end
        
        if verbose
            fprintf('✅ Consistency enforcement complete\n');
        end
    end
end

% =================== Local helpers ===================

function val = getOption(opts, field, default)
    % Get option value or return default
    if isfield(opts, field)
        val = opts.(field);
    else
        val = default;
    end
end

function [names, Zlist] = normalize_uncertainties(Uin)
    if iscell(Uin)
        Zlist = Uin(:)';
        names = arrayfun(@(i)sprintf('U%d',i), 1:numel(Zlist), 'UniformOutput', false);
    elseif isstruct(Uin)
        assert(all(isfield(Uin,{'name','Z'})), 'Uncertainty struct needs .name and .Z');
        names = cellfun(@char, {Uin.name}, 'UniformOutput', false);
        Zlist = cellfun(@(z)z, {Uin.Z}, 'UniformOutput', false);
    else
        error('uncertainties must be a cell array or a struct array.');
    end
end

function [M_names, M_uses_idx] = normalize_models(Min, U_names)
    if iscell(Min)
        M_uses_idx = Min(:)';
        M_names    = arrayfun(@(i)sprintf('M%d',i), 1:numel(M_uses_idx), 'UniformOutput', false);
    elseif isstruct(Min)
        assert(all(isfield(Min,{'name','uses'})), 'Model struct needs .name and .uses');
        M_names = cellfun(@char, {Min.name}, 'UniformOutput', false);
        M_uses_idx = cell(1,numel(M_names));
        for k = 1:numel(Min)
            usesK = Min(k).uses;
            if isnumeric(usesK)
                M_uses_idx{k} = usesK(:)';
            elseif iscellstr(usesK) || (iscell(usesK) && all(cellfun(@ischar,usesK)))
                M_uses_idx{k} = map_names_to_idx(usesK, U_names);
            elseif ischar(usesK) || isstring(usesK)
                % Handle single name as string/char
                M_uses_idx{k} = map_names_to_idx({char(usesK)}, U_names);
            else
                error('Model "%s": .uses must be numeric indices or cellstr of names.', Min(k).name);
            end
        end
    else
        error('model_defs must be a cell array or a struct array.');
    end
end

function idx = map_names_to_idx(names, universe)
    idx = zeros(1,numel(names));
    for i = 1:numel(names)
        pos = find(strcmp(universe, names{i}), 1, 'first');
        assert(~isempty(pos), 'Unknown uncertainty name "%s".', names{i});
        idx(i) = pos;
    end
end

% NOTE: stack_independent_cPZ has been extracted to a standalone function
%       in stack_independent_cPZ.m to enable unit testing.
%       The function is now called from the external file.
