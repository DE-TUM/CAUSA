function [weights_raw, weights_pct, mode] = attributionLp(cz, col_groups)
%MMSCORE.ADAPT.ATTRIBUTIONLP  iFS-core port of SEAMS compute_attribution_lp.
%
%   [w_raw, w_pct, mode] = mmscore.adapt.attributionLp(cz, col_groups)
%
%   Reads the constrained geometry (G,A,b) from an mms.rep.CZ and solves the
%   same per-(source,dim) LP: attribution = (max-min)/2 of G(d,source_cols)*xi
%   over {A*xi=b, |xi|<=1}. Unconstrained -> L1 mass sum|G(d,cols)|.
%   Phase-0 validated: bit-identical to SEAMS compute_attribution_lp (max |dw|=0),
%   reproduces the ranking inversion.
    G = cz.G; A = cz.A; b = cz.b;
    n = size(G, 1); p = size(G, 2); s = numel(col_groups);

    if size(A, 1) > 0 && all(A(:) == 0) && any(b(:) ~= 0)               % OD2b census (no-op by default)
        od2b_census('F32:attributionLp:14', 'all-zero A, max|b|=%.17g', max(abs(b(:))));
    end
    if size(A, 1) == 0 || all(A(:) == 0) % OD2b B4: rows, not isempty
        mode = 'exact_unconstrained';
        weights_raw = zeros(n, s);
        for si = 1:s
            cols = col_groups{si};
            for d = 1:n, weights_raw(d, si) = sum(abs(G(d, cols))); end
        end
    else
        mode = 'exact_lp';
        weights_raw = zeros(n, s);
        lb = -ones(p, 1); ub = ones(p, 1);
        opts = optimoptions('linprog', 'Display', 'none', 'Algorithm', 'dual-simplex');
        [A, b] = lp_scale_rows(A, b);   % same set, rows scaled (eval_fix/lp_scaling/PREREG.md)

        % P2, the same rule as src/trace/compute_attribution_lp.m. Emptiness
        % is a property of the SET, not of a source, so test it once. This
        % branch used to map an empty set to an attribution of 0, which makes
        % an unavailable value indistinguishable from a source that genuinely
        % contributes nothing -- the defect that hid the brake case.
        [~, ~, feas] = linprog(zeros(p, 1), [], [], A, b, lb, ub, opts);
        if feas ~= 1
            mode = 'undefined_infeasible_set';
            weights_raw(:) = NaN;
        else
        for si = 1:s
            cols = col_groups{si};
            if isempty(cols), continue; end
            for d = 1:n
                f = zeros(p, 1); f(cols) = G(d, cols);
                if all(f == 0), weights_raw(d, si) = 0; continue; end   % valid zero
                [fs, fscale] = lp_scale_objective(f);   % optimum multiplied back
                [~, fmin, ex1] = linprog( fs, [], [], A, b, lb, ub, opts);
                [~, fmax, ex2] = linprog(-fs, [], [], A, b, lb, ub, opts);
                if ex1 == 1 && ex2 == 1
                    weights_raw(d, si) = ((-fmax) - fmin) * fscale / 2;
                else
                    % Set already proved non-empty, so this is a SOLVER
                    % failure. Substituting the L1 mass, as this branch used
                    % to, fabricates an over-approximation and reports it as
                    % exact.
                    weights_raw(d, si) = NaN;
                end
            end
        end
        end
    end
    weights_pct = zeros(n, s);
    for d = 1:n
        tot = sum(weights_raw(d, :));
        if tot > 0, weights_pct(d, :) = weights_raw(d, :) / tot * 100; else, weights_pct(d, :) = NaN; end
    end
end
