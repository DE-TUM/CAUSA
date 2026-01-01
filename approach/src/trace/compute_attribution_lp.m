function [weights_raw, weights_pct, mode, dev_lo, dev_hi, status] = compute_attribution_lp(G, A, b, col_groups)
%COMPUTE_ATTRIBUTION_LP  Exact per-source attribution via LP for constrained zonotopes.
%
%   [weights_raw, weights_pct, mode, dev_lo, dev_hi, status] = ...
%       compute_attribution_lp(G, A, b, col_groups)
%
%   STATUS (P2) — an n x s int8 matrix. A VALID ZERO AND AN UNAVAILABLE VALUE
%   MUST NOT SHARE AN ENCODING; conflating them is what hid the brake defect,
%   where an infeasible feasible set returned an attribution of 0 that read as
%   "this source contributes nothing".
%
%     0  STATUS_OK          weights_raw is a number and means it. A zero here
%                           is a VALID zero: the masked objective is
%                           identically zero over a non-empty feasible set.
%     1  STATUS_INFEASIBLE  {A xi = b, |xi| <= 1} is EMPTY, so no attribution
%                           is defined for any source. weights_raw = NaN.
%     2  STATUS_SOLVER_FAIL the set is non-empty but linprog did not return an
%                           optimum (iteration limit, numerical trouble).
%                           weights_raw = NaN. NOT silently replaced by the L1
%                           over-approximation, which would fabricate a
%                           measurement.
%     3  STATUS_UNSUPPORTED no linprog available. weights_raw carries the L1
%                           mass, which OVER-approximates under coupling; mode
%                           is 'approx_l1_no_lp' and the value must not be
%                           reported as an exact attribution.
%
%   Callers must propagate NaN. It must not become 0, satisfy a rule, take a
%   rank, or count as a successful prediction.
%
%   For a constrained zonotope {c + G*xi : A*xi = b, ||xi||_inf <= 1},
%   computes the exact contribution of each source to each dimension by
%   solving a pair of LPs per (source, dimension):
%
%     max/min  G(d, source_cols) * xi_source
%     s.t.     A * xi = b,  -1 <= xi <= 1
%
%   The attribution is the half-width: (max - min) / 2.
%
%   AUTO-DISPATCH:
%     If A is empty (unconstrained zonotope), falls back to the cheap
%     per-column L1 mass: sum(|G(d, source_cols)|).  This is exact for
%     unconstrained sets and avoids the LP overhead.
%
%   INPUTS
%     G          — n x p generator matrix
%     A          — m x p constraint matrix ([] if unconstrained)
%     b          — m x 1 constraint vector ([] if unconstrained)
%     col_groups — cell array of column index vectors, one per source.
%                  EACH PHYSICAL xi MUST APPEAR IN AT MOST ONE GROUP: the
%                  groups partition a subset of the columns, they do not
%                  cover them more than once. Violating that hands the LP two
%                  independent copies of one generator coefficient, free to
%                  take opposite extremes simultaneously, and the objective
%                  masking below then faithfully optimises a quantity whose
%                  inputs are wrong. This is checked, not assumed — see
%                  assert_columns_disjoint.
%
%   OUTPUTS
%     weights_raw — n x s matrix: raw attribution per (dimension, source)
%     weights_pct — n x s matrix: percentage attribution (rows sum to 100,
%                   or NaN if total = 0 in that dimension)
%     mode        — 'exact_unconstrained' or 'exact_lp'
%     dev_lo,     — n x s matrices: the DEVIATION interval of
%     dev_hi        G(d, cols) * xi_cols over the feasible set, so that
%                   [dev_lo(d,si), dev_hi(d,si)] is the image of source si on
%                   dimension d measured about the image centre. weights_raw
%                   is its half-width. Callers combining several paths of ONE
%                   source need the interval, not just the half-width:
%                   intersecting half-widths is only valid when the per-path
%                   images are symmetric about a common centre, which a
%                   constrained set does not guarantee (SEMANTICS.md §2).

    n = size(G, 1);
    p = size(G, 2);
    s = numel(col_groups);

    assert_columns_disjoint(col_groups);

    % ------------------------------------------------------------------ %
    %  Auto-dispatch: unconstrained -> cheap L1, constrained -> LP
    % ------------------------------------------------------------------ %
    status = zeros(n, s, 'int8');

    if size(A, 1) > 0 && all(A(:) == 0) && any(b(:) ~= 0)               % OD2b census (no-op by default)
        od2b_census('F32:compute_attribution_lp:84', 'all-zero A, max|b|=%.17g', max(abs(b(:))));
    end
    if size(A, 1) == 0 || all(A(:) == 0) % OD2b B4: rows, not isempty
        % No constraint row: the box is the feasible set, so the masked
        % maximum IS the L1 mass (free variation -- see the audit's F1).
        mode = 'exact_unconstrained';
        [weights_raw, dev_lo, dev_hi] = compute_l1_attribution(G, col_groups, n, s);
    elseif has_optim_toolbox()
        mode = 'exact_lp';
        [weights_raw, dev_lo, dev_hi, status] = ...
            compute_lp_attribution(G, A, b, col_groups, n, p, s);
    else
        warning('compute_attribution_lp:noOptimToolbox', ...
            ['Optimization Toolbox (linprog) not found -- falling back to ', ...
             'L1-mass attribution. This OVERAPPROXIMATES contribution when ', ...
             'sources are coupled by constraints; treat weights as upper bounds.']);
        mode = 'approx_l1_no_lp';
        [weights_raw, dev_lo, dev_hi] = compute_l1_attribution(G, col_groups, n, s);
        status(:) = int8(3);
    end

    % ------------------------------------------------------------------ %
    %  Normalize to percentages per dimension
    % ------------------------------------------------------------------ %
    weights_pct = zeros(n, s);
    for d = 1:n
        total = sum(weights_raw(d, :));   % NaN propagates: an undefined row
                                          % has no percentage split
        if total > 0
            weights_pct(d, :) = weights_raw(d, :) / total * 100;
        else
            weights_pct(d, :) = NaN;
        end
    end
end

function tf = has_optim_toolbox()
tf = exist('linprog', 'file') == 2 || exist('linprog', 'file') == 6;
end


function [weights_raw, dev_lo, dev_hi] = compute_l1_attribution(G, col_groups, n, s)
%COMPUTE_L1_ATTRIBUTION  Per-column L1 mass — exact for unconstrained sets.
%   With xi free in the box, the image of the source on row d is symmetric
%   about the image centre, so the deviation interval is [-w, +w].
    weights_raw = zeros(n, s);
    dev_lo      = zeros(n, s);
    dev_hi      = zeros(n, s);
    for si = 1:s
        cols = col_groups{si};
        for d = 1:n
            w = sum(abs(G(d, cols)));
            weights_raw(d, si) = w;
            dev_lo(d, si)      = -w;
            dev_hi(d, si)      =  w;
        end
    end
end


function assert_columns_disjoint(col_groups)
%ASSERT_COLUMNS_DISJOINT  No generator coefficient may belong to two groups.
%   A reconvergent source used to be handed in once per backward path, giving
%   the same physical xi two disjoint column blocks; the LP could then drive
%   the two copies to opposite extremes at once and the source's contribution
%   came out doubled (24 instead of 12 on the diamond — SEMANTICS.md §2).
%   Grouping is the caller's job; this only refuses the input that made the
%   old behaviour possible.
    seen = [];
    for si = 1:numel(col_groups)
        cols = col_groups{si}(:)';
        if isempty(cols), continue; end
        dup = intersect(seen, cols);
        if ~isempty(dup)
            error('compute_attribution_lp:duplicateColumns', ...
                ['Column(s) [%s] appear in more than one attribution group. ' ...
                 'Each physical generator coefficient must belong to exactly ' ...
                 'one source, or the LP optimises two independent copies of ' ...
                 'one xi and double-counts the source.'], num2str(dup));
        end
        seen = [seen, cols]; %#ok<AGROW>
    end
end

function [weights_raw, dev_lo, dev_hi, status] = compute_lp_attribution(G, A, b, col_groups, n, p, s)
%COMPUTE_LP_ATTRIBUTION  LP-based exact attribution for constrained sets.
%
%   For each source and dimension, solves:
%     maximize   G(d, source_cols) * xi_source
%     subject to A * xi = b,  -1 <= xi <= 1
%
%   and the symmetric minimization.  Attribution = (max - min) / 2.
%
%   Uses the FULL xi vector in the LP (all p generators), with the
%   objective picking out only the source's columns.  This correctly
%   accounts for constraints that couple source generators with others.

    weights_raw = zeros(n, s);
    dev_lo      = zeros(n, s);
    dev_hi      = zeros(n, s);
    status      = zeros(n, s, 'int8');
    lb = -ones(p, 1);
    ub =  ones(p, 1);

    opts = optimoptions('linprog', 'Display', 'none', 'Algorithm', 'dual-simplex');

    % ------------------------------------------------------------------ %
    %  VACUOUS-ROW GUARD (the tau_gg class), before ANY solver call.
    %
    %  A row of exact zeros with a zero right-hand side is 0.xi = 0: it holds
    %  for every xi and constrains nothing. It is not harmless to leave in.
    %  Handing linprog a rank-deficient equality system makes it return a
    %  NON-OPTIMAL vertex together with exitflag 1 -- a wrong answer reported
    %  as a success. satellite/tau_gg arrives with 17 such rows and yields a
    %  half-width of 0 where the truth is 1e-08, and 0 is precisely the value
    %  a threshold predicate is SATISFIED by.
    %
    %  A zero row with a NONZERO right-hand side is the opposite: 0.xi = b is
    %  unsatisfiable, so the set is empty. That is decided HERE, exactly,
    %  rather than left to the solver's feasibility tolerance.
    %
    %  P1 does not cover this. P1 restored the full global column space so no
    %  row loses its support; these rows are vacuous in the arriving
    %  representation itself, with or without that restoration.
    % ------------------------------------------------------------------ %
    if size(A, 1) > 0 && size(A, 2) == 0, A = zeros(size(A, 1), size(G, 2)); end % OD2b B4: rows, not isempty: m x 0 keeps its rows
    if size(A, 1) > 0
        row_scale = max(abs(A), [], 2);
        vacuous   = row_scale < 1e-15;
        if any(vacuous & abs(b(:)) >= 1e-15)
            weights_raw(:) = NaN;
            dev_lo(:)      = NaN;
            dev_hi(:)      = NaN;
            status(:)      = int8(1);   % INFEASIBLE, decided without the solver
            return;
        end
        A(vacuous, :) = [];
        b(vacuous)    = [];
    end
    % Rows scaled by their largest entry (eval_fix/lp_scaling/PREREG.md): the
    % same set, and no row left below the solver's tolerances.
    A0 = A; b0 = b;                      % unscaled, for the certificate export
    [A, b] = lp_scale_rows(A, b);

    % ------------------------------------------------------------------ %
    %  P2: test EMPTINESS ONCE, before any objective.
    %
    %  Feasibility is a property of {A xi = b, |xi| <= 1} alone, not of any
    %  source. If the set is empty, no source has a defined attribution and
    %  the honest answer is "undefined" for all of them -- not 0, which is
    %  what this function used to return and what made an empty set read as
    %  "every source contributes nothing".
    % ------------------------------------------------------------------ %
    [~, ~, feas_flag] = linprog(zeros(p, 1), [], [], A, b, lb, ub, opts);
    if feas_flag ~= 1
        weights_raw(:) = NaN;
        dev_lo(:)      = NaN;
        dev_hi(:)      = NaN;
        if feas_flag == -2
            status(:) = int8(1);      % INFEASIBLE
        else
            status(:) = int8(2);      % could not decide feasibility
        end
        return;
    end

    for si = 1:s
        cols = col_groups{si};
        if isempty(cols), continue; end

        for d = 1:n
            % Objective: sum of G(d, source_cols) * xi_source_cols
            % In terms of full xi vector: f(j) = G(d,j) if j in source_cols, else 0
            f = zeros(p, 1);
            f(cols) = G(d, cols);

            if all(f == 0)
                % VALID ZERO. The feasible set is non-empty (checked above)
                % and the masked objective is identically zero, so the
                % half-width really is 0. status stays 0.
                weights_raw(d, si) = 0;
                dev_lo(d, si)      = 0;
                dev_hi(d, si)      = 0;
                continue;
            end

            % Maximize: linprog minimizes, so negate for max
            [fs, fscale] = lp_scale_objective(f);   % optimum multiplied back (PREREG.md)
            [~, fval_min, exitflag_min] = linprog( fs, [], [], A, b, lb, ub, opts);
            [~, fval_max, exitflag_max] = linprog(-fs, [], [], A, b, lb, ub, opts);
            fval_min = fval_min * fscale; fval_max = fval_max * fscale;

            ok_pair = (exitflag_min == 1) && (exitflag_max == 1);
            if ok_pair
                val_min = fval_min;
                val_max = -fval_max;
                % A maximum below the minimum is impossible over a non-empty
                % feasible set, so it means the solver returned a non-optimal
                % point under a success flag. Reject it as a solver failure
                % rather than publish a negative half-width. Relative slack:
                % these objectives span many orders of magnitude.
                slack = 1e-9 * max([1, abs(val_min), abs(val_max)]);
                if val_max < val_min - slack
                    ok_pair = false;
                end
            end
            if ok_pair
                weights_raw(d, si) = max((val_max - val_min) / 2, 0);
                dev_lo(d, si)      = val_min;
                dev_hi(d, si)      = val_max;
            else
                % The set was proved non-empty above, so an objective that
                % fails here is a SOLVER failure, not emptiness. Returning 0
                % would invent a zero; returning the L1 mass -- what this
                % branch used to do -- would invent an over-approximation and
                % present it as exact. Both are fabricated measurements.
                weights_raw(d, si) = NaN;
                dev_lo(d, si)      = NaN;
                dev_hi(d, si)      = NaN;
                status(d, si)      = int8(2);
            end
            lp_record('compute_attribution_lp', f, A0, b0, weights_raw(d, si));   % no-op by default
        end
    end
end
