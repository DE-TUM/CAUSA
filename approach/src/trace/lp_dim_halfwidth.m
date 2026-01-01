function [hw, lo, hi, status] = lp_dim_halfwidth(S, d)
%LP_DIM_HALFWIDTH  Exact half-width of one dimension of a constrained zonotope,
%   with emptiness reported rather than silently returned as zero.
%
%   [hw, lo, hi, status] = lp_dim_halfwidth(S, d)
%
%   S is a struct (or object) carrying c, G and optionally A, b, describing
%
%       Z = { c + G xi : A xi = b , ||xi||_inf <= 1 }
%
%   Returns the half-width (hi-lo)/2 of state dimension D, its endpoints, and a
%   STATUS in {'ok', 'infeasible', 'solver_fail', 'no_dim'}.
%
%   WHY NOT phase0-gate/lp_marginal_support. That helper returns 0 when the
%   support LP reports an empty set. Zero is the half-width of a point, and a
%   threshold predicate is SATISFIED by it. An empty set has no half-width at
%   all: it is infeasibility, and a rule evaluated against it must come out
%   undefined, not satisfied. This function therefore returns NaN with
%   status 'infeasible', which evaluate_rule turns into 'undefined_magnitude'.
%
%   The unconstrained case is closed-form (sum of |G(d,:)|) and the constrained
%   case is the 2-LP support pair; both are the same quantity, and the branch is
%   taken on whether a constraint block exists, never on its contents.

    hw = NaN; lo = NaN; hi = NaN; status = 'solver_fail';

    c = S.c;
    G = S.G;
    if isempty(d) || ~isscalar(d) || d < 1 || d > size(c, 1)
        status = 'no_dim';
        return;
    end

    g = G(d, :);
    p = size(G, 2);

    A = []; b = [];
    try, A = S.A; catch, end
    try, b = S.b; catch, end
    if p == 0
        % OD2b B5: a set with no generator columns is a point -- unless it
        % carries a row 0 = b_i ~= 0, which makes it EMPTY. Emptiness is
        % decided before the point shortcut (the same order fix as B4).
        if size(A, 1) > 0 && any(abs(b(:)) >= 1e-15)
            status = 'infeasible';
            return;
        end
        hw = 0; lo = c(d); hi = c(d); status = 'ok';
        return;
    end

    % ---- drop rows that constrain nothing, and catch the ones that cannot
    % be satisfied at all, BEFORE going anywhere near the solver ----
    % A row of exact zeros with a zero right-hand side is vacuous: 0.xi = 0
    % holds for every xi. Leaving such rows in is not harmless. Handing
    % linprog a rank-deficient equality system (satellite/tau_gg arrives with
    % 17 all-zero rows) makes it return a NON-OPTIMAL vertex together with
    % exitflag 1 -- a wrong answer reported as a success. That produced a
    % half-width of 0 where the true value is 1e-08, and 0 is the value a
    % threshold predicate is satisfied by.
    %
    % A row of zeros with a NONZERO right-hand side is the opposite case:
    % 0.xi = 30 is unsatisfiable, so the set is empty. That is decided here,
    % exactly, rather than left to the solver's feasibility tolerance -- the
    % brake and automotive infeasible representations are of this form.
    if size(A, 1) > 0 && size(A, 2) == 0, A = zeros(size(A, 1), numel(g)); end % OD2b B4: rows, not isempty: m x 0 keeps its rows
    if size(A, 1) > 0
        if size(A, 2) == 0, row_scale = zeros(size(A, 1), 1); else, row_scale = max(abs(A), [], 2); end
        vacuous   = row_scale < 1e-15;
        if any(vacuous & abs(b(:)) >= 1e-15)
            status = 'infeasible';
            return;
        end
        A(vacuous, :) = [];
        b(vacuous)    = [];
    end

    if size(A, 1) == 0 % OD2b B4: rows, not isempty
        hw = sum(abs(g));
        lo = c(d) - hw;
        hi = c(d) + hw;
        status = 'ok';
        return;
    end

    o  = optimoptions('linprog', 'Display', 'none');
    lb = -ones(p, 1);
    ub =  ones(p, 1);
    % Rows and objective scaled by their largest entry, the optimum
    % multiplied back (eval_fix/lp_scaling/PREREG.md). Same set, same objective.
    A0 = A; b0 = b;                      % unscaled, for the certificate export
    [A, b] = lp_scale_rows(A, b);
    [gs, gscale] = lp_scale_objective(g(:));
    [~, fmax, ef1] = linprog(-gs, [], [], A, b, lb, ub, o);
    [~, fmin, ef2] = linprog( gs, [], [], A, b, lb, ub, o);
    fmax = fmax * gscale; fmin = fmin * gscale;

    if ef1 == -2 || ef2 == -2
        status = 'infeasible';
        return;
    end
    if ef1 ~= 1 || ef2 ~= 1
        status = 'solver_fail';
        return;
    end

    hi = c(d) - fmax;    % linprog minimised -g, so -fmax is the max of g
    lo = c(d) + fmin;

    % A maximum below the minimum is arithmetically impossible over a nonempty
    % feasible set, so it means the solver returned a non-optimal point under a
    % success flag. Report that as a failure instead of publishing a negative
    % half-width. The slack is relative: these dimensions span many orders of
    % magnitude (satellite torques ~1e-08, wind power ~1e+03).
    slack = 1e-9 * max([1, abs(lo), abs(hi)]);
    if hi < lo - slack
        hw = NaN; lo = NaN; hi = NaN;
        status = 'solver_fail';
        return;
    end

    hw = max((hi - lo) / 2, 0);
    % OD2b C1: no snap. Widths are certified (eval_fix/lp_scaling), so a tiny
    % positive half-width is a measurement, and a declared 0 is exactly what
    % makes a threshold predicate come out SATISFIED.
    status = 'ok';
    lp_record('lp_dim_halfwidth', g, A0, b0, hw);   % certificate export (no-op by default)
end
