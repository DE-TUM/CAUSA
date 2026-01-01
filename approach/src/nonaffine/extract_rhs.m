function rhs = extract_rhs(expr)
%EXTRACT_RHS  Get an evaluatable expression from the relation's expression string.
%   For multi-equation expressions (e.g., "MAP = ...; CO = MAP / SVR"),
%   returns a chained script: "MAP = ...; result_ = MAP / SVR".
%   Returns empty if the expression is descriptive text, not an equation.
%
%   Standalone (shared by run_mms_scenario and relation_affine_certificate).

    rhs = '';

    % Skip descriptive text
    if ~contains(expr, '='), return; end
    if contains(expr, 'depends on') || contains(expr, 'also depends'), return; end
    if contains(expr, 'scales with'), return; end
    if contains(expr, 'affects') || contains(expr, 'coupled through'), return; end

    % Split on ; for multi-equation
    parts = regexp(expr, ';\s*', 'split');

    % Filter to parts that contain '=' (skip trailing text)
    eqs = {};
    for i = 1:numel(parts)
        p = strtrim(parts{i});
        if contains(p, '=') && ~isempty(regexp(p, '^\s*[\w]+\s*=', 'once'))
            eqs{end+1} = p; %#ok<AGROW>
        end
    end
    if isempty(eqs), return; end

    if numel(eqs) == 1
        % Single equation: return just the RHS
        tok = regexp(eqs{1}, '^\s*[\w]+\s*=\s*(.+)$', 'tokens', 'once');
        if ~isempty(tok)
            rhs = strtrim(tok{1});
        end
    else
        % Multi-equation chain: return as script with result_ = last RHS
        script = '';
        for i = 1:numel(eqs)-1
            script = [script eqs{i} '; ']; %#ok<AGROW>
        end
        % Last equation → assign to result_
        tok = regexp(eqs{end}, '^\s*[\w]+\s*=\s*(.+)$', 'tokens', 'once');
        if ~isempty(tok)
            script = [script 'result_ = ' strtrim(tok{1})];
            rhs = script;
        end
    end
end
