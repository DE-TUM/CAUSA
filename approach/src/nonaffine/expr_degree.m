function d = expr_degree(rhs, vars)
%EXPR_DEGREE  Exact polynomial degree of an expression in the given variables.
%   d = EXPR_DEGREE(rhs, vars) parses the MATLAB right-hand side RHS and
%   returns its degree as a polynomial in VARS (cell of names): 0, 1, 2, ...,
%   or Inf when it is not a polynomial in them (division by a non-constant, a
%   non-integer or variable exponent, a function of a variable). Decided from
%   the syntax alone: no value is evaluated except an exponent literal, and
%   there is no numerical tolerance, so a term like -2.9868e-14*a_orb has
%   degree 1 however small its coefficient. Anything not recognised raises
%   mmscore:expr:degreeParse; the caller then treats the degree as undecided.
%   (LABELS_PREREG.md amendment 1: r = 0 iff degree <= 1, checked symbolically.)
    toks = lex(rhs);
    p = 1;
    [d, p] = parse_sum(toks, p, vars);
    if p <= numel(toks)
        error('mmscore:expr:degreeParse', 'unexpected "%s" in: %s', toks(p).s, rhs);
    end
end

function toks = lex(s)
    toks = struct('k', {}, 's', {});
    i = 1; n = numel(s);
    while i <= n
        c = s(i);
        if isspace(c), i = i + 1; continue; end
        m = regexp(s(i:end), '^(\d+\.?\d*([eE][-+]?\d+)?|\.\d+([eE][-+]?\d+)?)', 'match', 'once');
        if ~isempty(m), toks(end+1) = struct('k', 'num', 's', m); i = i + numel(m); continue; end %#ok<AGROW>
        m = regexp(s(i:end), '^[a-zA-Z_]\w*', 'match', 'once');
        if ~isempty(m), toks(end+1) = struct('k', 'name', 's', m); i = i + numel(m); continue; end %#ok<AGROW>
        if i < n && any(strcmp(s(i:i+1), {'.*', './', '.^'}))
            toks(end+1) = struct('k', 'op', 's', s(i+1)); i = i + 2; continue; %#ok<AGROW>
        end
        if any(c == '+-*/^(),')
            toks(end+1) = struct('k', 'op', 's', c); i = i + 1; continue; %#ok<AGROW>
        end
        error('mmscore:expr:degreeParse', 'unsupported character "%s" in: %s', c, s);
    end
end

function tf = is_op(toks, p, ops)
    tf = p <= numel(toks) && strcmp(toks(p).k, 'op') && any(strcmp(toks(p).s, ops));
end

function [d, p] = parse_sum(toks, p, vars)
    [d, p] = parse_prod(toks, p, vars);
    while is_op(toks, p, {'+', '-'})
        [d2, p] = parse_prod(toks, p + 1, vars);
        d = max(d, d2);
    end
end

function [d, p] = parse_prod(toks, p, vars)
    [d, p] = parse_unary(toks, p, vars);
    while is_op(toks, p, {'*', '/'})
        op = toks(p).s;
        [d2, p] = parse_unary(toks, p + 1, vars);
        if op == '*'
            d = d + d2;
        elseif d2 ~= 0
            d = Inf;
        end
    end
end

function [d, p] = parse_unary(toks, p, vars)
    if is_op(toks, p, {'+', '-'})
        [d, p] = parse_unary(toks, p + 1, vars);
    else
        [d, p] = parse_pow(toks, p, vars);
    end
end

function [d, p] = parse_pow(toks, p, vars)
    [d, p] = parse_primary(toks, p, vars);
    while is_op(toks, p, {'^'})
        p = p + 1;
        sgn = 1;
        while is_op(toks, p, {'+', '-'})
            if toks(p).s == '-', sgn = -sgn; end
            p = p + 1;
        end
        if p <= numel(toks) && strcmp(toks(p).k, 'num') && ~is_op(toks, p + 1, {'^'})
            n = sgn * str2double(toks(p).s); p = p + 1;
            if d == 0
                % constant base: stays constant
            elseif n >= 0 && n == fix(n)
                d = d * n;
            else
                d = Inf;
            end
        else
            [de, p] = parse_primary(toks, p, vars);
            if de > 0 || d > 0, d = Inf; end
        end
    end
end

function [d, p] = parse_primary(toks, p, vars)
    if p > numel(toks)
        error('mmscore:expr:degreeParse', 'unexpected end of expression');
    end
    t = toks(p);
    if strcmp(t.k, 'num')
        d = 0; p = p + 1;
    elseif strcmp(t.k, 'name')
        if is_op(toks, p + 1, {'('})
            p = p + 2; d = 0;
            if ~is_op(toks, p, {')'})
                [da, p] = parse_sum(toks, p, vars); d = max(d, da);
                while is_op(toks, p, {','})
                    [da, p] = parse_sum(toks, p + 1, vars); d = max(d, da);
                end
            end
            if ~is_op(toks, p, {')'}), error('mmscore:expr:degreeParse', 'missing ")"'); end
            p = p + 1;
            if d > 0, d = Inf; end                   % a function of a variable
        else
            d = double(any(strcmp(vars, t.s))); p = p + 1;
        end
    elseif is_op(toks, p, {'('})
        [d, p] = parse_sum(toks, p + 1, vars);
        if ~is_op(toks, p, {')'}), error('mmscore:expr:degreeParse', 'missing ")"'); end
        p = p + 1;
    else
        error('mmscore:expr:degreeParse', 'unexpected "%s"', t.s);
    end
end
