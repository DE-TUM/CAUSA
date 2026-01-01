function [tm, why] = intervalRemainder(E, H, tau)
%INTERVALREMAINDER  The remainder of a relation CORA's Taylor model cannot evaluate
%   (min, max; user rule 2026-10-01; fixture eval_fix/phase2/fixtures_hinge/PH_hinge):
%   g - linear bounded RIGOROUSLY over the inputs' hull by outward-rounded interval
%   arithmetic (mmscore.state.oiv), inflated by the pre-registered tau like every
%   remainder, and added to lambda by the caller. Same output fields as
%   mmscore.state.taylorRemainder.
%
%   linear part  secant slopes over the hull, (g(c + r_j e_j) - g(c - r_j e_j)) / (2 r_j);
%                at a kink at the operating point this is the averaged slope. The
%                bound below is rigorous for ANY linear part; the choice sets tightness.
%   bound        min/max rewritten as (a + b -/+ |a - b|)/2 (rewriteMinMax), the error
%                term built and expanded in exact rationals (sym(x, 'f')), so the linear
%                parts cancel, then evaluated over the hull with every literal and every
%                rounded operation widened outward.
%   err_expr     the error-term text evaluated (inputs as zzin<j>zz, literals via oiv.lit),
%                kept for the A6 step-1 magnitude check; '' in taylorRemainder
%   rem_nearest  the same error term evaluated in round-to-nearest (mmscore.state.niv),
%                without oiv's outward widening: the A6 split's width-dependent part; the
%                difference to rem_raw is padding (amendment A6, 2026-10-08). [NaN NaN] if
%                the nearest evaluation fails (A6 then keeps this remainder fixed).
%   why          '' | 'remainder_failed' (the bound could not be formed; tm.error says why)
%                | 'remainder_unbounded'
    why = '';
    m = numel(E.inputs);
    tm = struct('centre', zeros(1, m), 'hull', H, 'g_c', 0, 'grad', zeros(1, m), ...
        'coef', zeros(1, m), 'rem_raw', [0 0], 'rem_nearest', [0 0], 'err_expr', '', 'rem', [0 0], 'shift', 0, 'factor', 0, ...
        'tau', tau, 'expr_safe', E.rhs_safe, 'in_safe', {E.in_safe}, ...
        'method', 'interval hull, outward rounding; secant slopes; min/max via abs identity');
    rad = (H(:, 2) - H(:, 1))' / 2;
    tm.centre = (H(:, 1) + H(:, 2))' / 2;
    try
        g = @(u) eval_at(E, u);
        tm.g_c = g(tm.centre);
        for j = 1:m
            if rad(j) > 0
                up_ = tm.centre; dn_ = tm.centre;
                up_(j) = H(j, 2); dn_(j) = H(j, 1);
                tm.grad(j) = (g(up_) - g(dn_)) / (H(j, 2) - H(j, 1));
            end
        end
        tm.coef = tm.grad .* rad;
        % symbolic error term, inputs as neutral placeholders (as classifyExpression)
        rhs = E.rhs_safe;
        [~, ord] = sort(cellfun(@numel, E.in_safe), 'descend');
        ph = arrayfun(@(j) sprintf('zzin%dzz', j), 1:m, 'UniformOutput', false);
        for j = ord
            rhs = regexprep(rhs, ['(?<![A-Za-z0-9_])' E.in_safe{j} '(?![A-Za-z0-9_])'], ph{j});
        end
        cn = setdiff(fieldnames(E.ws), E.in_safe);
        for c = cn(:)'
            v = E.ws.(c{1});
            if ~isnumeric(v) || ~isscalar(v), continue; end
            if strcmp(c{1}, 'pi_val'), val = 'pi'; else, val = sprintf('(%.17g)', v); end
            rhs = regexprep(rhs, ['(?<![A-Za-z0-9_])' c{1} '(?![A-Za-z0-9_])'], val);
        end
        rhs = mmscore.state.rewriteMinMax(rhs);
        V = sym(ph);
        err = str2sym(rhs) - sym(tm.g_c, 'f');
        for j = 1:m
            err = err - sym(tm.grad(j), 'f') * (V(j) - sym(tm.centre(j), 'f'));
        end
        err = expand(err);
        s = char(err);
        if contains(s, 'pi'), error('mmscore:state:oiv', 'pi in the error term is not bounded here'); end
        s = regexprep(s, '(?<![A-Za-z0-9_.])(\d+(\.\d+)?([eE][+-]?\d+)?)', 'mmscore.state.oiv.lit(''$1'')');
        box = struct();
        for j = 1:m, box.(ph{j}) = mmscore.state.oiv(H(j, 1), H(j, 2)); end
        R = eval_box(s, box);
        if ~isa(R, 'mmscore.state.oiv'), R = mmscore.state.oiv(double(R)); end
        rlo = R.lo; rhi = R.hi;
        tm.rem_nearest = nearest_bound(s, H, ph);   % A6: same term, round-to-nearest
        tm.err_expr = s;                            % A6 step-1 check (d); inputs are zzin<j>zz
    catch ME
        why = 'remainder_failed'; tm.error = ['interval hull bound: ' ME.message]; return;
    end
    if ~(isfinite(rlo) && isfinite(rhi) && isfinite(tm.g_c) && all(isfinite(tm.coef)))
        why = 'remainder_unbounded'; return;
    end
    tm.rem_raw = [rlo, rhi];
    M = abs(tm.g_c) + sum(abs(tm.coef)) + max(abs(rlo), abs(rhi));
    d = tau * M;
    lo = rlo - d; hi = rhi + d;
    tm.rem = [lo, hi];
    tm.shift = (lo + hi) / 2;
    f = max(hi - tm.shift, tm.shift - lo);
    while tm.shift + f < hi || tm.shift - f > lo
        f = f + eps(f);
    end
    tm.factor = f;
end

function rn = nearest_bound(s, H, ph)
%NEAREST_BOUND  The error term in round-to-nearest (mmscore.state.niv), for the A6 split.
    try
        box = struct();
        for j = 1:numel(ph), box.(ph{j}) = mmscore.state.niv(H(j, 1), H(j, 2)); end
        R = eval_box(strrep(s, 'mmscore.state.oiv.lit', 'mmscore.state.niv.lit'), box);
        if ~isa(R, 'mmscore.state.niv'), R = mmscore.state.niv(double(R)); end
        rn = [R.lo, R.hi];
    catch
        rn = [NaN, NaN];
    end
end

function v = eval_at(E, u)
%EVAL_AT  g at a point (floats), in the relation's own workspace.
    ws = E.ws;
    for j = 1:numel(E.in_safe), ws.(E.in_safe{j}) = u(j); end
    v = eval_ws(E.rhs_safe, ws);
    if ~isnumeric(v) || ~isscalar(v) || ~isfinite(v)
        error('mmscore:state:oiv', 'g is not a finite scalar at a hull point');
    end
end

function ir__v = eval_box(ir__s, ir__box)
    ir__n = fieldnames(ir__box);
    for ir__i = 1:numel(ir__n), eval([ir__n{ir__i} ' = ir__box.(ir__n{ir__i});']); end
    ir__v = eval(ir__s);
end

function ir__v = eval_ws(ir__s, ir__ws)
    ir__n = fieldnames(ir__ws);
    for ir__i = 1:numel(ir__n), eval([ir__n{ir__i} ' = ir__ws.(ir__n{ir__i});']); end
    ir__v = eval(ir__s);
end
