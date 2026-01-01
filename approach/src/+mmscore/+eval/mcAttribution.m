function out = mcAttribution(inp, N, nSeeds)
%MMSCORE.EVAL.MCATTRIBUTION  BUCKET-3 (fresh) Monte-Carlo attribution oracle.
%
%   out = mmscore.eval.mcAttribution(inp, N, nSeeds)
%
%   inp = attrib_inputs from query_backward_weighted: struct(G,A,b,col_groups,d).
%   Estimates, INDEPENDENTLY of the LP, the SAME quantity compute_attribution_lp
%   computes: for each source i, the marginal contribution to the target's
%   extent = ( max - min ) / 2 of  G(d, col_groups{i}) * xi  over the feasible
%   set  { A*xi = b, |xi| <= 1 }  (unconstrained: the box). This definition is
%   fixed to match the LP BEFORE running — the oracle and the LP measure the
%   identical geometric quantity, so any disagreement is a finding, not a
%   units mismatch.
%
%   Sampling: N uniform draws from the feasible set per seed (box i.i.d. for the
%   unconstrained case; hit-and-run along the constraint null-space for the
%   constrained case), nSeeds independent chains -> cross-seed CI. The sample
%   range is a CONSISTENT (one-sided, converging-from-below) estimator of the LP
%   range: MC <= LP, gap -> 0 as N grows. Exact (0) for phantom sources; order-
%   preserving for ranking.
    if nargin < 2, N = 100000; end
    if nargin < 3, nSeeds = 5; end
    G = inp.G; A = inp.A; b = inp.b; cg = inp.col_groups; d = inp.d;
    s = numel(cg); p = size(G,2);
    gd = G(d,:);

    if size(A, 1) > 0 && all(A(:) == 0) && any(b(:) ~= 0)               % OD2b census (no-op by default)
        od2b_census('F32:mcAttribution:30', 'all-zero A, max|b|=%.17g', max(abs(b(:))));
    end
    % Empty feasible set { A xi=b, |xi|<=1 }: every contribution is undefined
    % (NaN), as in compute_attribution_lp (infeasible LP -> NaN). Check once.
    if size(A, 1) > 0 && ~all(A(:) == 0) % OD2b B4: rows, not isempty
        [~, feasible] = feasiblePoint(A, b, p);
        if ~feasible
            % OD2b C8: an EMPTY feasible set has no admissible value, so no
            % contribution is defined -- not "every source contributes 0".
            od2b_census('C8:mcAttribution:32', 'infeasible -> NaN');
            out.contrib = NaN(1, s); out.ci_lo = NaN(1, s); out.ci_hi = NaN(1, s);
            out.per_seed = NaN(nSeeds, s); out.N = N; out.nSeeds = nSeeds;
            out.rank = NaN(1, s); out.mode = 'infeasible';
            return;
        end
    end

    per = zeros(nSeeds, s);
    for seed = 1:nSeeds
        rng(1000 + seed);                 % deterministic per seed (Date/rand guidance)
        Xi = sampleFeasible(A, b, p, N);  % p x N
        proj = gd * Xi;                   % 1 x N would lose per-source; do per source:
        for i = 1:s
            cols = cg{i};
            if isempty(cols), per(seed,i) = 0; continue; end
            vi = gd(cols) * Xi(cols, :);  % 1 x N  source i's additive contribution to x_d
            per(seed, i) = (max(vi) - min(vi)) / 2;
        end
    end
    out.contrib = mean(per, 1);
    out.ci_lo   = min(per, [], 1);
    out.ci_hi   = max(per, [], 1);
    out.per_seed = per;
    out.N = N; out.nSeeds = nSeeds;
    % ranking by MC contribution (1 = largest)
    [~, ord] = sort(out.contrib, 'descend');
    rk = zeros(1,s); rk(ord) = 1:s; out.rank = rk;
end

function Xi = sampleFeasible(A, b, p, N)
    cz_assert_rows(A, 'src/+mmscore/+eval/mcAttribution.m:68');   % OD2b B4: unreached on v2, unfixed by design; loud if an m x 0 block arrives
    if isempty(A) || all(A(:) == 0)
        Xi = 2*rand(p, N) - 1;            % uniform in the box
        return;
    end
    % constrained: hit-and-run on { A xi = b, |xi| <= 1 }
    xi0 = feasiblePoint(A, b, p);
    Nb = null(A);                          % p x k orthonormal null-space basis
    k = size(Nb, 2);
    Xi = zeros(p, N);
    if k == 0                              % fully determined -> single point
        Xi = repmat(xi0, 1, N); return;
    end
    x = xi0; burn = 2000; thin = 3; step = 0; got = 0;
    total = burn + thin*N;
    while got < N
        step = step + 1;
        u = Nb * randn(k, 1); u = u / norm(u);       % random direction in null(A)
        % xi = x + lambda*u must stay in [-1,1]^p  (vectorized bounds)
        nz = abs(u) > 1e-14;
        t1 = (-1 - x(nz)) ./ u(nz);
        t2 = ( 1 - x(nz)) ./ u(nz);
        lo = max(min(t1, t2));
        hi = min(max(t1, t2));
        if isempty(lo) || hi <= lo, continue; end
        lam = lo + (hi - lo)*rand;
        x = x + lam*u;
        x = min(max(x, -1), 1);                       % numerical safety
        if step > burn && mod(step - burn, thin) == 0
            got = got + 1; Xi(:, got) = x;
        end
        if step > total + 10*N, break; end            % safety
    end
    if got < N, Xi = Xi(:, 1:got); end
end

function [xi0, feasible] = feasiblePoint(A, b, p)
    opts = optimoptions('linprog','Display','none');
    [As, bs] = lp_scale_rows(A, b);   % same set, rows scaled (PREREG.md)
    [xi0, ~, flag] = linprog(zeros(p,1), [], [], As, bs, -ones(p,1), ones(p,1), opts);
    feasible = (flag == 1) && ~isempty(xi0);
    if ~feasible, xi0 = zeros(p,1); return; end
    xi0 = min(max(xi0, -1), 1);
end
