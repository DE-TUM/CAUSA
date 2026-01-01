function prep = prepare_expr_eval(expr, symbols, c_global)
%PREPARE_EXPR_EVAL  Parse a relation expression into an evaluatable form.
%
%   Shared front-end for try_eval_jacobian (coupling coefficient) and
%   taylm_remainder (conservative remainder bound via CORA Taylor models).
%
%   Standalone (shared by run_mms_scenario and relation_affine_certificate).
%
%   PREP fields:
%     .ok         — RHS extracted and evaluatable structure prepared
%     .rhs_safe   — RHS with symbols renamed to eval-safe names
%     .ws         — workspace struct: safe-name -> centre value / constant
%     .involved   — scenario symbols appearing in the RHS (cell)
%     .involved_idx — their global row indices
%     .builtins_used — MATLAB builtins called in the RHS
%
%   UNKNOWN NAMES ARE AN ERROR. A token that is neither a scenario symbol, a
%   known constant (g, pi) nor a builtin raises mmscore:expr:unknownName, whose
%   message is
%       unknown name(s) [n1,n2,...] in expression: <expr>
%   (read the list back with unknown_names). The relation is then undefined: it
%   is never evaluated with a substitute value. Until 2026-09-30 such a token
%   was silently set to 1.0, which is how `pi` evaluated as 1.0 on 29 MSL
%   relations (eval_fix/msl_parser_check.md, eval_fix/UNKNOWN_NAME_CENSUS.md).

    prep = struct('ok', false, 'rhs_safe', '', 'ws', struct(), ...
        'involved', {{}}, 'involved_idx', [], 'builtins_used', {{}});

    expr_in = expr;

    % --- Pre-process before RHS extraction ---
    expr = strrep(expr, '+=', '= 0 +');           % += : derivative is of the added term
    expr = regexprep(expr, '\(t\)', '');           % remove function-call (t)

    % --- Extract the evaluatable RHS ---
    rhs = extract_rhs(expr);
    if isempty(rhs), return; end

    % Strip trailing parenthetical comments: "... (some note)"
    rhs = regexprep(rhs, '\s*\([a-zA-Z ]{4,}\)$', '');

    % --- Build variable workspace ---
    % Physical constants (universal, not domain-specific). Each is stored under
    % the safe name the renaming below gives its token: make_safe_name('pi') is
    % 'pi_val'. It used to be stored under 'pi_', which no token maps to, so
    % `pi` was never resolved (eval_fix/msl_parser_check.md).
    ws = struct('g', 9.81, make_safe_name('pi'), pi);

    % All scenario symbols
    for i = 1:numel(symbols)
        safe = make_safe_name(symbols{i});
        ws.(safe) = c_global(i);
    end

    % --- Identify tokens: involved scenario symbols vs unresolved params ---
    %   Negative lookbehind excludes the exponent of scientific-notation
    %   literals (the "e7" in "1e7", the "e-3" in "2.5e-3") so numeric
    %   constants are not mistaken for unresolved parameters.
    word_toks = regexp(rhs, '(?<![0-9.])([a-zA-Z_]\w*)', 'match');
    matlab_builtins = {'sin','cos','tan','exp','log','sqrt','abs','max','min','ones','zeros'};
    involved = {};
    involved_idx = [];
    unresolved = {};
    builtins_used = {};
    for ti = 1:numel(word_toks)
        t = word_toks{ti};
        safe = make_safe_name(t);
        sym_hit = find(strcmp(symbols, t), 1);
        if ~isempty(sym_hit)
            if ~ismember(t, involved)
                involved{end+1} = t;           %#ok<AGROW>
                involved_idx(end+1) = sym_hit; %#ok<AGROW>
            end
        elseif ismember(t, matlab_builtins)
            if ~ismember(t, builtins_used)
                builtins_used{end+1} = t; %#ok<AGROW>
            end
        elseif ~isfield(ws, safe) && ~strcmp(t, 'dummy_')
            if ~ismember(t, unresolved)
                unresolved{end+1} = t; %#ok<AGROW>
            end
        end
    end
    if ~isempty(unresolved)
        error('mmscore:expr:unknownName', ...
              'unknown name(s) [%s] in expression: %s', ...
              strjoin(unresolved, ','), expr_in);
    end

    % --- Rename symbols in the expression to safe names ---
    rhs_safe = rhs;
    % Sort by length descending so longer names are replaced first
    all_names = [symbols(:)', word_toks(:)'];
    all_names = unique(all_names);
    [~, ord] = sort(cellfun(@numel, all_names), 'descend');
    all_names = all_names(ord);
    for ni = 1:numel(all_names)
        nm = all_names{ni};
        safe = make_safe_name(nm);
        if ~strcmp(nm, safe)
            rhs_safe = regexprep(rhs_safe, ['(?<![a-zA-Z0-9_])' nm '(?![a-zA-Z0-9_])'], safe);
        end
    end

    prep.ok = true;
    prep.rhs_safe = rhs_safe;
    prep.ws = ws;
    prep.involved = involved;
    prep.involved_idx = involved_idx;
    prep.builtins_used = builtins_used;
end
