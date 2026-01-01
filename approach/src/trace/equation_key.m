function [key, ok] = equation_key(expr)
%EQUATION_KEY  Canonical identity of a relation's equation.
%
%   [key, ok] = equation_key(expr)
%
%   Returns a canonical key for a linear equation, so that two edges can be
%   tested for "same equation" without ever comparing raw expression text.
%
%   WHY THIS EXISTS. The corpus encodes ONE n-ary equation as SEVERAL binary
%   relations, one per upstream symbol, each with its own relation id and all
%   carrying the same expression:
%
%       DD1  d_disc_cold -> d_disc   e1 = 1*e6 + 1*e9 + 2.02682e-09
%       DD2  d_growth    -> d_disc   e1 = 1*e6 + 1*e9 + 2.02682e-09
%
%   Those are not two relations; they are two argument slots of one equation.
%   Keying a merge on the relation id reads them as independent determinations
%   and intersects where they must sum, which UNDER-ESTIMATES the source —
%   the one failure SEMANTICS.md §3 forbids outright. The identity that
%   matters is the equation.
%
%   CANONICAL FORM: target, then the symbol -> coefficient map in sorted
%   symbol order, then the offset. The key is built from the PARSED NUMBERS,
%   never from the source text, so two equations written differently but
%   meaning the same thing agree, and two that merely look alike do not.
%   Numbers are rendered with %.17g, which round-trips a double uniquely, so
%   key equality is exactly numeric equality of the canonical form. Negative
%   zero is normalised to zero.
%
%   OK = false means "not a linear equation I can canonicalise" — an
%   inequality (`g_bridge <= c_max`), prose carried by an identity relation
%   (`P_solar and SOC_post coupled through eclipse power budget`), a
%   non-linear term, or anything unparsed. Callers must then treat the edge
%   as its own group. See query_backward_weighted, which counts these.
%
%   Accepts: sums and differences, unary sign, numeric coefficients on either
%   side of `*`, division by a constant, parentheses, and scientific
%   notation. Rejects: inequalities, symbol*symbol, division by a symbol, and
%   any left-hand side that is not a single bare symbol.

    key = ''; ok = false;
    if nargin < 1 || isempty(expr) || ~ischar(expr)
        return;
    end

    % Inequalities and comparisons are not equations.
    if any(expr == '<') || any(expr == '>')
        return;
    end

    eq = find(expr == '=');
    if numel(eq) ~= 1
        return;   % no '=', or '==' / multiple assignments
    end

    lhs = strtrim(expr(1:eq-1));
    rhs = strtrim(expr(eq+1:end));
    if isempty(lhs) || isempty(rhs)
        return;
    end

    [ltf, lok] = parse_linear(lhs);
    if ~lok, return; end
    % The left-hand side must be a single bare symbol: that symbol is the
    % equation's target. `2*y = ...` is not normalised, it is refused.
    if numel(ltf.syms) ~= 1 || ltf.coefs(1) ~= 1 || ltf.offset ~= 0
        return;
    end
    target = ltf.syms{1};

    [rtf, rok] = parse_linear(rhs);
    if ~rok, return; end

    [syms, order] = sort(rtf.syms);
    coefs = rtf.coefs(order);

    parts = cell(1, numel(syms));
    for i = 1:numel(syms)
        parts{i} = sprintf('%s:%s', syms{i}, num17(coefs(i)));
    end
    key = sprintf('%s|%s|%s', target, strjoin(parts, ','), num17(rtf.offset));
    ok = true;
end


function s = num17(v)
%NUM17  Exact, round-trippable rendering of a double; -0 normalised to 0.
    if v == 0, v = 0; end
    s = sprintf('%.17g', v);
end


% ---------------------------------------------------------------------------
% a small recursive-descent parser for linear expressions
% ---------------------------------------------------------------------------

function [tf, ok] = parse_linear(str)
%PARSE_LINEAR  Linear form of STR as struct('syms', {..}, 'coefs', [..],
%   'offset', d), or ok = false if STR is not linear.
    tf = empty_form(); ok = false;
    [tok, tok_ok] = tokenize(str);
    if ~tok_ok, return; end
    pos = 1;
    [tf, pos, ok] = p_expr(tok, pos);
    if ~ok, return; end
    if pos <= numel(tok)
        ok = false;   % trailing junk
    end
end


function [tf, pos, ok] = p_expr(tok, pos)
    [tf, pos, ok] = p_term(tok, pos);
    if ~ok, return; end
    while pos <= numel(tok) && (strcmp(tok{pos}, '+') || strcmp(tok{pos}, '-'))
        op = tok{pos}; pos = pos + 1;
        [rhs, pos, ok] = p_term(tok, pos);
        if ~ok, return; end
        if strcmp(op, '-'), rhs = scale_form(rhs, -1); end
        tf = add_form(tf, rhs);
    end
end


function [tf, pos, ok] = p_term(tok, pos)
    [tf, pos, ok] = p_factor(tok, pos);
    if ~ok, return; end
    while pos <= numel(tok) && (strcmp(tok{pos}, '*') || strcmp(tok{pos}, '/'))
        op = tok{pos}; pos = pos + 1;
        [rhs, pos, ok] = p_factor(tok, pos);
        if ~ok, return; end
        if strcmp(op, '*')
            if isempty(tf.syms)
                tf = scale_form(rhs, tf.offset);
            elseif isempty(rhs.syms)
                tf = scale_form(tf, rhs.offset);
            else
                ok = false; return;    % symbol * symbol is not linear
            end
        else
            if ~isempty(rhs.syms) || rhs.offset == 0
                ok = false; return;    % division by a symbol or by zero
            end
            tf = scale_form(tf, 1 / rhs.offset);
        end
    end
end


function [tf, pos, ok] = p_factor(tok, pos)
    tf = empty_form(); ok = false;
    if pos > numel(tok), return; end
    sgn = 1;
    while pos <= numel(tok) && (strcmp(tok{pos}, '+') || strcmp(tok{pos}, '-'))
        if strcmp(tok{pos}, '-'), sgn = -sgn; end
        pos = pos + 1;
    end
    if pos > numel(tok), return; end

    t = tok{pos};
    if strcmp(t, '(')
        pos = pos + 1;
        [tf, pos, ok] = p_expr(tok, pos);
        if ~ok, return; end
        if pos > numel(tok) || ~strcmp(tok{pos}, ')')
            ok = false; return;
        end
        pos = pos + 1;
    elseif is_number_token(t)
        tf = empty_form(); tf.offset = str2double(t);
        if isnan(tf.offset), ok = false; return; end
        pos = pos + 1; ok = true;
    elseif is_name_token(t)
        tf = empty_form(); tf.syms = {t}; tf.coefs = 1;
        pos = pos + 1; ok = true;
    else
        ok = false; return;
    end
    tf = scale_form(tf, sgn);
end


function tf = empty_form()
    tf = struct('syms', {{}}, 'coefs', [], 'offset', 0);
end


function tf = scale_form(tf, k)
    tf.coefs  = tf.coefs * k;
    tf.offset = tf.offset * k;
end


function a = add_form(a, b)
    for i = 1:numel(b.syms)
        j = find(strcmp(a.syms, b.syms{i}), 1);
        if isempty(j)
            a.syms{end+1} = b.syms{i};   %#ok<AGROW>
            a.coefs(end+1) = b.coefs(i); %#ok<AGROW>
        else
            a.coefs(j) = a.coefs(j) + b.coefs(i);
        end
    end
    a.offset = a.offset + b.offset;
end


function [tok, ok] = tokenize(str)
%TOKENIZE  Numbers (with scientific notation), identifiers, and operators.
    tok = {}; ok = true;
    i = 1; n = numel(str);
    while i <= n
        c = str(i);
        if isspace(c)
            i = i + 1;
        elseif any(c == '+-*/()')
            tok{end+1} = c; %#ok<AGROW>
            i = i + 1;
        elseif isdigit_(c) || (c == '.' && i < n && isdigit_(str(i+1)))
            j = i;
            while j <= n && (isdigit_(str(j)) || str(j) == '.'), j = j + 1; end
            % exponent, but only if it really is one: 1e-9, not e9 the symbol
            if j <= n && (str(j) == 'e' || str(j) == 'E')
                k = j + 1;
                if k <= n && (str(k) == '+' || str(k) == '-'), k = k + 1; end
                if k <= n && isdigit_(str(k))
                    while k <= n && isdigit_(str(k)), k = k + 1; end
                    j = k;
                end
            end
            tok{end+1} = str(i:j-1); %#ok<AGROW>
            i = j;
        elseif isletter(c) || c == '_'
            j = i;
            while j <= n && (isletter(str(j)) || isdigit_(str(j)) || str(j) == '_')
                j = j + 1;
            end
            tok{end+1} = str(i:j-1); %#ok<AGROW>
            i = j;
        else
            ok = false; return;   % character we do not understand
        end
    end
end


function tf = isdigit_(c)
    tf = c >= '0' && c <= '9';
end


function tf = is_number_token(t)
    tf = ~isempty(t) && (isdigit_(t(1)) || t(1) == '.');
end


function tf = is_name_token(t)
    tf = ~isempty(t) && (isletter(t(1)) || t(1) == '_');
end
