function [tm, why] = taylorRemainder(E, H, syms, ctr, tau)
%TAYLORREMAINDER  S7: the order-1 Taylor model of a non-linear equation over
%   the interval hull H of its inputs' D sets [12.1-L1, L2, L3].
%
%   E    equation record (mmscore.state.compute): inputs, rhs_safe, ws, in_safe
%   H    numel(E.inputs) x 2, the inputs' D sets (computed in topological
%        order, so upstream lambda factors are already in them)
%   tau  pre-registered relative safety inflation (DESIGN.md §7.4)
%
%   tm.centre   hull midpoints c_j               [12.1-L1 "centre of the hull"]
%   tm.g_c      the model's constant term
%   tm.grad     the model's OWN degree-1 coefficients, per unit of u_j - c_j
%               (CORA normalises u_j = c_j + rad_j * x_j, so grad = coef / rad)
%   tm.rem_raw  [lo hi], CORA's remainder as returned: not symmetrised, not
%               clamped, no corner screen, no cap on the number of inputs
%   tm.rem_nearest  [lo hi], = rem_raw here (no outward rounding is applied); the
%               A6 split's width-dependent part (amendment A6, 2026-10-08)
%   tm.rem      [lo hi] after the inflation delta = tau * M, M = |g_c| +
%               sum|coef| + max(|lo|,|hi|): CORA's interval class does not round
%               outward (DESIGN.md §7.4), so the model's float error is covered
%               by this margin and checked independently in Python (flint/arb)
%   tm.shift, tm.factor   [12.1-L3]: centre shift (lo+hi)/2 and one factor of
%               half-width (hi-lo)/2, rounded up so the represented interval
%               covers rem in floating point
%   why         '' or an undefined reason ('remainder_unbounded',
%               'remainder_failed')

    why = '';
    m = numel(E.inputs);
    tm = struct('centre', zeros(1, m), 'hull', H, 'g_c', 0, 'grad', zeros(1, m), ...
        'coef', zeros(1, m), 'rem_raw', [0 0], 'rem_nearest', [0 0], 'err_expr', '', 'rem', [0 0], 'shift', 0, 'factor', 0, ...
        'tau', tau, 'expr_safe', E.rhs_safe, 'in_safe', {E.in_safe}, 'method', ['taylm order 1, tolerance realmin, ' E.opt_method]);
    ws = E.ws;
    rad = zeros(1, m);
    for j = 1:m
        lo = H(j, 1); hi = H(j, 2);
        tm.centre(j) = (lo + hi) / 2;
        rad(j) = (hi - lo) / 2;
        if hi > lo
            % tolerance realmin: CORA would otherwise move every coefficient
            % below 1e-8 into the remainder (taylm.m:104, priv_compress.m:130);
            % it rejects 0 (taylm.m aux_checkInputArgs), so the smallest
            % positive normalised double is used (DESIGN.md 7.4)
            % opt_method: 'bnb' (DESIGN.md 8, amendment A-B), CORA's rigorous
            % branch-and-bound bounding of the truncated polynomial terms; 'int'
            % bounded x^4 through repeated products (P10 v1, run 1). The
            % method is passed in E.opt_method so it is fixed per run.
            ws.(E.in_safe{j}) = taylm(interval(lo, hi), 1, E.in_safe{j}, E.opt_method, 1e-3, realmin);
        else
            ws.(E.in_safe{j}) = lo;          % a degenerate input is a constant
        end
    end
    try
        t = eval_in_ws(E.rhs_safe, ws);
    catch ME
        why = 'remainder_failed'; tm.error = ME.message; return;
    end
    if isa(t, 'taylm')
        c = t.coefficients(:); mono = t.monomials; names = t.names_of_var;
        deg = mono(:, 1);
        tm.g_c = sum(c(deg == 0));
        rem = t.remainder;
        rlo = infimum(rem); rhi = supremum(rem);
        for r = find(deg >= 2)'                       % none at order 1; kept sound
            rlo = rlo - abs(c(r)); rhi = rhi + abs(c(r));
        end
        for r = find(deg == 1)'
            v = find(mono(r, 2:end) == 1, 1);
            j = find(strcmp(E.in_safe, names{v}), 1);
            tm.coef(j) = tm.coef(j) + c(r);
        end
    elseif isnumeric(t) && isscalar(t)
        tm.g_c = t; rlo = 0; rhi = 0;
    else
        why = 'remainder_failed'; tm.error = class(t); return;
    end
    if ~(isfinite(rlo) && isfinite(rhi) && isfinite(tm.g_c) && all(isfinite(tm.coef)))
        why = 'remainder_unbounded'; return;
    end
    for j = 1:m
        if rad(j) > 0, tm.grad(j) = tm.coef(j) / rad(j); end
    end
    tm.rem_raw = [rlo, rhi];
    tm.rem_nearest = [rlo, rhi];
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

function taylm__val = eval_in_ws(taylm__rhs, taylm__ws)
%EVAL_IN_WS  as taylm_remainder.m:184: variables become locals, then eval.
    taylm__names = fieldnames(taylm__ws);
    for taylm__i = 1:numel(taylm__names)
        eval([taylm__names{taylm__i} ' = taylm__ws.(taylm__names{taylm__i});']);
    end
    taylm__val = eval(taylm__rhs);
end
