function state_dump(outDir, label, S, fcsv, lpList, nlList, atList)
%STATE_DUMP  Rows of one scenario's mmscore.state result (Phase 2 validation).
%   Appends to the open CSV fcsv; returns nothing. lpList/nlList/atList are
%   file names of JSON-lines files (one object per line, %.17g numbers).
    for i = 1:numel(S.el)
        e = S.el(i);
        det = regexprep(e.detail, '[,\r\n"]', ' ');          % CORA's own message, if any
        fprintf(fcsv, '%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%d,%d,%s,%d\n', label, e.symbol, e.kind, ...
            e.D_status, num(e.D, 1), num(e.D, 2), e.B_status, num(e.B, 1), num(e.B, 2), ...
            strjoin(e.reasons, ';'), e.n_cancelled, numel(e.lambda), det, e.band_is_derived);
        if ~isempty(e.lp)
            L = e.lp;
            Rrows = arrayfun(@(r) L.R(r, :), 1:size(L.R, 1), 'UniformOutput', false);
            append(lpList, struct('label', label, 'element', e.symbol, 'g', L.g, 'k', L.k, ...
                'R', {Rrows}, 'rhs', L.rhs(:)', 'lo', L.lo, 'hi', L.hi, 'status', L.status));
        end
        if strcmp(e.kind, 'target') && ~isempty(e.lambda)
            own = e.lambda(strcmp({e.lambda.target}, e.symbol));
            for t = own
                append(nlList, struct('label', label, 'element', e.symbol, 'key', t.eq_key, ...
                    'expr_safe', t.expr_safe, 'in_safe', {t.in_safe}, 'inputs', {t.inputs}, ...
                    'hull', t.hull, 'centre', t.centre, 'g_c', t.g_c, 'coef', t.coef, ...
                    'grad', t.grad, 'rem_raw', t.rem_raw, 'rem', t.rem, 'shift', t.shift, ...
                    'factor', t.factor, 'tau', t.tau));
            end
        end
        if strcmp(e.kind, 'target') && strcmp(e.D_status, 'ok') && ~isempty(atList)
            try
                A = mmscore.state.attribution(S, e.symbol, true);
                append(atList, struct('label', label, 'element', e.symbol, 'sources', {A.sources}, ...
                    'a', A.a, 'a_lambda', A.a_lambda, 'r_e', A.r_e));
                atLp = strrep(atList, '_attr.jsonl', '_attrlp.jsonl');     % certificate export
                for k = 1:numel(A.lp)
                    L = A.lp(k).lp;
                    Rrows = arrayfun(@(r) L.R(r, :), 1:size(L.R, 1), 'UniformOutput', false);
                    append(atLp, struct('label', label, 'element', [e.symbol '|' A.lp(k).owner], ...
                        'g', L.g, 'k', L.k, 'R', {Rrows}, 'rhs', L.rhs(:)', 'lo', L.lo, 'hi', L.hi, ...
                        'status', L.status));
                end
            catch ME
                append(atList, struct('label', label, 'element', e.symbol, 'error', ME.message));
            end
        end
    end
end

function s = num(v, k)
    if isempty(v), s = ''; else, s = sprintf('%.17g', v(k)); end
end

function append(fname, obj)
    f = fopen(fname, 'a'); fprintf(f, '%s\n', tojson(obj)); fclose(f);
end

function s = tojson(x)
    if isstruct(x)
        fn = fieldnames(x); parts = cell(1, numel(fn));
        for i = 1:numel(fn), parts{i} = ['"' fn{i} '":' tojson(x.(fn{i}))]; end
        s = ['{' strjoin(parts, ',') '}'];
    elseif iscell(x)
        parts = cellfun(@tojson, x, 'UniformOutput', false);
        s = ['[' strjoin(parts, ',') ']'];
    elseif ischar(x) || isstring(x)
        s = ['"' strrep(strrep(char(x), '\', '\\'), '"', '\"') '"'];
    elseif islogical(x) && isscalar(x)
        if x, s = 'true'; else, s = 'false'; end
    elseif isnumeric(x)
        x = full(double(x));
        if isempty(x), s = '[]'; return; end
        if isvector(x) && size(x, 1) == 1 && ~isscalar(x)
            s = ['[' strjoin(arrayfun(@(v) numstr(v), x, 'UniformOutput', false), ',') ']'];
        elseif isscalar(x)
            s = numstr(x);
        else
            rows = arrayfun(@(r) tojson(x(r, :)), 1:size(x, 1), 'UniformOutput', false);
            if size(x, 2) == 1
                rows = arrayfun(@(r) numstr(x(r)), 1:size(x, 1), 'UniformOutput', false);
            end
            s = ['[' strjoin(rows, ',') ']'];
        end
    else
        s = 'null';
    end
end

function s = numstr(v)
    if isfinite(v), s = sprintf('%.17g', v);
    elseif isnan(v), s = '"NaN"';
    elseif v > 0, s = '"Inf"'; else, s = '"-Inf"'; end
end
