function [corr_defs, plan] = parse_correlations(corr_raw, symbols, element_ids, local_generators, local_A)
%PARSE_CORRELATIONS  Validate declared source correlations and plan the columns.
%
%   [corr_defs, plan] = PARSE_CORRELATIONS(corr_raw, symbols, ...
%                                          element_ids, local_generators, local_A)
%
%   corr_raw is the scenario's `correlations` array ALREADY normalised by the
%   loader's as_struct_array (struct([]) when the field is absent). The
%   normalisation stays in load_mms_scenario because as_struct_array and
%   has_content are local functions there and are not visible across files.
%
%   Implements the shared-factor, MARGINAL-PRESERVING correlation construct
%   (SEMANTICS.md §11). A scenario may carry a top-level array
%
%       "correlations": [ {"id":"C1","sources":["s_i","s_j"],
%                          "rho":0.5,"sign":1} ]
%
%   For a declared pair with L1 half-widths w_i, w_j and correlation rho:
%
%       source i  ->  private columns scaled by (1-rho), plus ONE shared-copy
%                     column of magnitude rho*w_i
%       source j  ->  likewise, shared-copy column rho*w_j
%       one row   ->  xi_shared_i - sign * xi_shared_j = 0
%
%   Both shared-copy columns live inside their OWN source's block, so the
%   element/column partition that attribution keys on is untouched and the
%   coupling enters only through the constraint row. At every rho the source's
%   own extent is unchanged: (1-rho)*w + rho*w = w.
%
%   A source in several correlations gets one shared-copy column per
%   correlation and private columns scaled by (1 - sum(rho)). That is the only
%   scaling for which every marginal is still preserved, so sum(rho) > 1 over
%   the correlations touching one source is rejected rather than renormalised
%   silently -- renormalising would change a declared rho behind the user's
%   back. This rule is an extension of the declared construct, which specifies
%   only the pairwise case; it is recorded in SEMANTICS.md §11.
%
%   INERTNESS. When the scenario carries no `correlations` field, corr_defs is
%   0x0 and plan.touched is false; the caller must then leave local_generators
%   and local_A exactly as they were. Nothing in this function is reached.
%
%   OUTPUTS
%     corr_defs : struct array (id, sources{1x2}, source_idx(1x2), rho, sign)
%     plan      : struct with fields
%                   .touched           - logical, true when any column changed
%                   .local_generators  - restructured (or the input, untouched)
%                   .local_A           - zero-padded for the added columns
%                   .shared_local_col  - numel(corr) x 2, the shared-copy column
%                                        index WITHIN each source's own block
%
%   See also LOAD_MMS_SCENARIO, APPLY_CORRELATIONS.

    corr_defs = struct('id', {}, 'sources', {}, 'source_idx', {}, 'rho', {}, 'sign', {});
    plan = struct('touched', false, ...
                  'local_generators', {local_generators}, ...
                  'local_A', {local_A}, ...
                  'shared_local_col', []);

    if isempty(corr_raw)
        return;                      % absent: not one byte of the input changes
    end
    raw = corr_raw;

    n = numel(symbols);
    m = numel(raw);
    src_idx = zeros(m, 2);
    rho = zeros(m, 1);
    sgn = zeros(m, 1);

    for k = 1:m
        entry = raw(k);
        cid = field_or(entry, 'id', sprintf('correlation#%d', k));

        % ---- sources: exactly two, resolvable, distinct ----
        if ~isfield(entry, 'sources')
            error('load_mms_scenario:CorrelationSources', ...
                'Correlation "%s" has no sources field.', cid);
        end
        s = entry.sources;
        if ischar(s) || isstring(s), s = cellstr(s); end
        if ~iscell(s), s = num2cell(s); end
        s = cellfun(@char, s(:)', 'UniformOutput', false);
        if numel(s) ~= 2
            error('load_mms_scenario:CorrelationArity', ...
                ['Correlation "%s" declares %d sources; the construct is ' ...
                 'defined for pairs only.'], cid, numel(s));
        end
        for t = 1:2
            j = find(strcmp(symbols, s{t}), 1);
            if isempty(j)
                j = find(strcmp(element_ids, s{t}), 1);
            end
            if isempty(j)
                error('load_mms_scenario:CorrelationUnknownSource', ...
                    'Correlation "%s" names unknown source "%s".', cid, s{t});
            end
            src_idx(k, t) = j;
        end
        if src_idx(k, 1) == src_idx(k, 2)
            error('load_mms_scenario:CorrelationSelf', ...
                'Correlation "%s" correlates source "%s" with itself.', cid, s{1});
        end

        % ---- rho in [0,1] ----
        r = field_or(entry, 'rho', []);
        if isempty(r) || ~isnumeric(r) || ~isscalar(r) || ~isfinite(r) || r < 0 || r > 1
            error('load_mms_scenario:CorrelationRho', ...
                'Correlation "%s": rho must be a real scalar in [0,1], got %s.', ...
                cid, mat2str(r));
        end
        rho(k) = double(r);

        % ---- sign exactly +1 or -1 ----
        g = field_or(entry, 'sign', []);
        if isempty(g) || ~isnumeric(g) || ~isscalar(g) || (g ~= 1 && g ~= -1)
            error('load_mms_scenario:CorrelationSign', ...
                'Correlation "%s": sign must be +1 or -1, got %s.', cid, mat2str(g));
        end
        sgn(k) = double(g);

        corr_defs(k).id         = cid; %#ok<AGROW>
        corr_defs(k).sources    = s;   %#ok<AGROW>
        corr_defs(k).source_idx = src_idx(k, :); %#ok<AGROW>
        corr_defs(k).rho        = rho(k); %#ok<AGROW>
        corr_defs(k).sign       = sgn(k); %#ok<AGROW>
    end

    % ---- marginal preservation is only possible when sum(rho) <= 1 ----
    rho_total = zeros(1, n);
    for k = 1:m
        rho_total(src_idx(k, 1)) = rho_total(src_idx(k, 1)) + rho(k);
        rho_total(src_idx(k, 2)) = rho_total(src_idx(k, 2)) + rho(k);
    end
    over = find(rho_total > 1 + 1e-12);
    if ~isempty(over)
        error('load_mms_scenario:CorrelationOverSubscribed', ...
            ['Source "%s" carries correlations summing to rho = %.17g > 1. ' ...
             'The marginal-preserving construct has no private share left; ' ...
             'declare smaller rho values rather than letting the loader ' ...
             'renormalise a declared correlation.'], symbols{over(1)}, rho_total(over(1)));
    end

    % ---- restructure the columns of every participating source ----
    Gs = local_generators;
    As = local_A;
    shared_local_col = zeros(m, 2);
    next_shared = zeros(1, n);   % how many shared-copy columns source i has so far

    w = zeros(1, n);
    for i = 1:n
        w(i) = sum(abs(Gs{i}));  % declared L1 half-width
    end

    participates = false(1, n);
    for k = 1:m
        participates(src_idx(k, 1)) = true;
        participates(src_idx(k, 2)) = true;
    end

    % Scale the private part once per source, then append one column per
    % correlation, in the order the correlations were declared.
    n_shared = zeros(1, n);
    for k = 1:m
        n_shared(src_idx(k, 1)) = n_shared(src_idx(k, 1)) + 1;
        n_shared(src_idx(k, 2)) = n_shared(src_idx(k, 2)) + 1;
    end
    for i = find(participates)
        Gs{i} = (1 - rho_total(i)) * Gs{i};
        Gs{i} = [Gs{i}, zeros(1, n_shared(i))];
        if ~isempty(As{i})
            As{i} = [As{i}, zeros(size(As{i}, 1), n_shared(i))];
        end
    end
    for k = 1:m
        for t = 1:2
            i = src_idx(k, t);
            next_shared(i) = next_shared(i) + 1;
            base = numel(Gs{i}) - n_shared(i);      % width before the appended block
            col  = base + next_shared(i);
            Gs{i}(col) = rho(k) * w(i);
            shared_local_col(k, t) = col;
        end
    end

    plan.touched          = true;
    plan.local_generators = Gs;
    plan.local_A          = As;
    plan.shared_local_col = shared_local_col;
end

function value = field_or(s, field_name, default_value)
%FIELD_OR  Local twin of the loader's get_field_or_default, which is a local
%   function of load_mms_scenario.m and therefore not visible from this file.
    if isstruct(s) && isfield(s, field_name)
        value = s.(field_name);
    else
        value = default_value;
    end
end
