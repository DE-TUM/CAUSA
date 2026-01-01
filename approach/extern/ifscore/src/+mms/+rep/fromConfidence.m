function Z = fromConfidence(mu, Sigma, alpha)
% FROMCONFIDENCE - CZ enclosure of the alpha-confidence region of
% N(mu, Sigma) via eigen-decomposition of the covariance ellipsoid
% (Sec. 4.1 "Probability distributions", design rule 1): generators
% q_i * sqrt(chi2_n(alpha) * lambda_i); univariate special case reduces to
% center mu, generator z_{alpha/2}*sigma. Mints one ID per generator
% (rank(Sigma) generators if singular).
%
% Note: the eigen-based construction is fixed by design rule 1; CORA's
% ellipsoid->zonotope conversions (e.g. sqrtm-based outer boxes) produce a
% different, non-eigen-aligned generator basis and are deliberately not used.
% Quantiles use base MATLAB only: chi2inv(p,k) == 2*gammaincinv(p,k/2).

if ~(isnumeric(alpha) && isscalar(alpha)) || ~(alpha > 0 && alpha < 1)
    error('mms:invalid_confidence', 'alpha must lie strictly in (0,1).');
end
if ~(isnumeric(mu) && iscolumn(mu))
    error('mms:dimension_mismatch', 'mu must be a column vector.');
end
n = size(mu, 1);
if ~(isnumeric(Sigma) && isequal(size(Sigma), [n n]))
    error('mms:dimension_mismatch', 'Sigma must be %d x %d.', n, n);
end
symTol = 1e-10 * max(1, norm(Sigma, 'fro'));
if norm(Sigma - Sigma', 'fro') > symTol
    error('mms:invalid_confidence', 'Sigma must be symmetric.');
end

Sym = (Sigma + Sigma') / 2;
[Q, D] = eig(Sym);
lam = diag(D);
lamTol = n * eps(max([abs(lam); 1]));
if any(lam < -lamTol)
    error('mms:invalid_confidence', 'Sigma must be positive semidefinite.');
end
keep = lam > lamTol;

k = 2 * gammaincinv(alpha, n / 2);          % chi2inv(alpha, n)
G = Q(:, keep) * diag(sqrt(k * lam(keep)));
gamma = size(G, 2);
ids = mms.id.mint(gamma);
Z = mms.rep.CZ(double(mu), G, zeros(0, gamma), zeros(0, 1), ids);
end
