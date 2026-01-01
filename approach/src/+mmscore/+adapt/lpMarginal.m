function r = lpMarginal(Z, dim)
%MMSCORE.ADAPT.LPMARGINAL  iFS-core HALF-width marginal of one dimension.
%
%   r = mmscore.adapt.lpMarginal(Z, dim)   % Z an mms.rep.CZ
%
%   r = ( support(Z,+e_dim) + support(Z,-e_dim) ) / 2 = (max_x x_dim - min_x x_dim)/2
%   via the iFS core's exact support engine (mms.decide.support). Matches SEAMS
%   design_freedom_kept/compute_radius: unconstrained -> sum|G(dim,:)|;
%   constrained -> lp_marginal_radius(...)/2. (Phase-0: agreement to 9e-16.)
    n = Z.n;
    e = zeros(n, 1); e(dim) = 1;
    if Z.nGen > 0 && ~Z.emptyFlag
        % the 1-row image, objective and rows scaled, result multiplied back
        % (eval_fix/lp_scaling/PREREG.md) -- via lpMarginalRaw
        r = mmscore.adapt.lpMarginalRaw(Z.G, Z.A, Z.b, dim);
        if ~isfinite(r), r = NaN; return; end   % OD2b C2: an empty set has no extent (not 0, "pinned")
        r = r / 2;
        return;
    end
    v = mms.decide.support(Z, [e, -e]);
    if any(~isfinite(v)), r = NaN; return; end   % OD2b C2: empty set (-Inf support) -> undefined
    r = (v(1) + v(2)) / 2;
end
