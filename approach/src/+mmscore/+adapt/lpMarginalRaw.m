function r = lpMarginalRaw(G, A, b, dim)
%MMSCORE.ADAPT.LPMARGINALRAW  iFS-core FULL-width marginal from raw (G,A,b).
%
%   r = mmscore.adapt.lpMarginalRaw(G, A, b, dim)
%
%   Drop-in for SEAMS lp_marginal_radius(G,A,b,dim): returns the FULL interval
%   width max(x_dim) - min(x_dim) over {c+G*xi : A*xi=b, |xi|<=1}, computed via
%   the iFS support engine (build mms.rep.CZ, support in +/- e_dim). Center is
%   irrelevant to the width, so c = 0. NaN if the set is empty/unbounded.
    % Only row DIM matters for its width, so the support is taken of the
    % 1-row image G(dim,:) xi. That row and every constraint row are scaled
    % by their largest entry and the result is multiplied back
    % (eval_fix/lp_scaling/PREREG.md). The iFS core's LPs are not edited; the
    % scaling is applied to the data they receive. Same set.
    g0 = G(dim, :); A0 = A; b0 = b;      % unscaled, for the certificate export
    [g, s] = lp_scale_objective(g0);
    if size(A, 1) > 0, [A, b] = lp_scale_rows(A, b); end % OD2b B4: rows, not isempty
    cz = mmscore.adapt.toCZ(0, g, A, b);
    v = mms.decide.support(cz, [1, -1]);
    if any(~isfinite(v)), r = NaN; lp_record('lpMarginalRaw', g0, A0, b0, NaN); return; end
    r = (v(1) + v(2)) * s;   % (max x_dim) + (-min x_dim) = full width
    lp_record('lpMarginalRaw', g0, A0, b0, r / 2);   % half-width; no-op by default
end
