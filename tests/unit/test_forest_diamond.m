function [npass, nfail] = test_forest_diamond()
%TEST_FOREST_DIAMOND  Port of SEAMS tests/test_forest_diamond.m to MMSCORE.
%
%   STEP-2 ROLE: REGRESSION GUARD, corpus-routed. It asserts that the
%   all-affine reconvergent diamond is admitted and propagates SOUNDLY. The
%   reconvergence fix changes ATTRIBUTION (who gets credited how much), not
%   propagation (what the sets are), so every number here must be unmoved by
%   Step 3. Its numeric counterpart — what x1 actually contributes to x4 — is
%   tests/test_attribution_diamond.m.
%
%   ROUTING. SEAMS ran this through run_mms_forest. MMSCORE has no forest
%   runner: src/+mmscore/+prop/runForest.m:5-7 is a Phase-2 seam that throws
%   unconditionally (and, as of this commit, has no callers at all). The port
%   therefore routes through mmscore.prop.runScenario, which propagates the
%   same relations over the iFS core, and reads marginals off results.models
%   via interval(), so constraint rows are respected and never raw
%   generator-sum widths. Unlike SEAMS it resolves the owning model from the
%   scenario's declared ownership rather than by widest generator — see
%   owning_model_interval for why that heuristic compared two different
%   stages of the computation.
%
%   WHAT SEAMS WAS TESTING, and what carries over. SEAMS used this case to
%   turn assumption B1 into a measured result: the undirected model graph is
%   NOT a forest (4 nodes, 4 affine edges, one reconvergent cycle), so the
%   original upr_check_forest would hard-reject it. MMSCORE's runScenario has
%   no forest admission check, so the B1-admission half of the SEAMS test has
%   no counterpart here and is deliberately not ported. The half that does
%   carry over — and the half that matters for reconvergence — is the
%   SOUNDNESS comparison against the exact joint LP, plus the confirmation
%   that the structure really is cycle-bearing rather than a chain.
%
%   GROUND TRUTH — the exact joint LP, recomputed from the scenario data.
%   Every relation is x_t = k * x_s with zero offset, so every variable is
%   x_i = K_i * x1 with K = [1, 2, 3, 6]. The exact joint-feasible x1 is the
%   intersection over all variables of (native_i / K_i), and each marginal is
%   K_i times that interval. For a linear equality-constrained box this
%   analytic reduction IS the joint LP. It is derived from the native bands
%   and affine coefficients in the JSON — not hard-coded, and not read back
%   out of the propagation being tested.
%
%   NEEDS THE SUBSTRATE. This file requires MATLAB with CORA and the
%   Optimization Toolbox. It has never been executed in the Linux container,
%   so unlike the substrate-free tests its result is unverified there; both
%   fixes below were made by reading, not by running. Run it via
%   phase2-gate/lp_report.

    fprintf('\n=== forest diamond: all-affine reconvergent propagation ===\n');
    npass = 0; nfail = 0;

    TOL   = 1e-6;
    names = {'x1', 'x2', 'x3', 'x4'};

    repo_root   = fileparts(fileparts(mfilename('fullpath')));
    json_path   = fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', ...
                           'forest_diamond_mms.json');
    scenario_id = 'diamond_mms_01_affine_reconvergent_coupling';

    scenario = load_mms_scenario(json_path, scenario_id);

    % ---- exact joint-LP ground truth, from the scenario data -------------
    aff = scenario.relations(strcmp({scenario.relations.upr_type}, 'affine'));
    [npass, nfail] = tally(numel(aff) == 4, npass, nfail, ...
        sprintf('diamond has 4 affine relations (got %d)', numel(aff)));

    K = cumulative_gains(aff, 'x1');
    Kv     = zeros(1, 4);
    native = zeros(4, 2);
    for i = 1:4
        Kv(i) = K(names{i});
        u = scenario.uncertainties(strcmp({scenario.uncertainties.symbol}, names{i}));
        gr = u.global_row;
        cc = u.Z.c(gr);
        ww = sum(abs(u.Z.G(gr, :)));
        native(i, :) = [cc - ww, cc + ww];
    end

    [npass, nfail] = tally(isequal(Kv, [1 2 3 6]), npass, nfail, ...
        sprintf('cumulative gains from x1 are [1 2 3 6] (got [%s])', ...
                num2str(Kv)));

    lo1 = -inf; hi1 = inf;
    for i = 1:4
        a = native(i, 1) / Kv(i);
        b = native(i, 2) / Kv(i);
        lo1 = max(lo1, min(a, b));
        hi1 = min(hi1, max(a, b));
    end
    [npass, nfail] = tally(lo1 <= hi1, npass, nfail, ...
        'diamond joint LP is feasible');

    gt = zeros(4, 2);
    for i = 1:4
        e1 = Kv(i) * lo1;
        e2 = Kv(i) * hi1;
        gt(i, :) = [min(e1, e2), max(e1, e2)];
    end

    % ---- propagate -------------------------------------------------------
    results = mmscore.prop.runScenario(json_path, scenario_id, struct( ...
        'verbose', false, 'forward_symbol', 'x1', 'query_symbol', 'x4'));

    % ---- the structure really is reconvergent ----------------------------
    n_nodes = numel(results.graph.nodes);
    n_edges = numel(results.graph.edges);
    [npass, nfail] = tally(n_nodes == 4 && n_edges == 4, npass, nfail, ...
        sprintf('diamond graph is 4 nodes / 4 edges (got %d / %d)', ...
                n_nodes, n_edges));
    [npass, nfail] = tally(n_edges > n_nodes - 1, npass, nfail, ...
        'diamond is cycle-bearing, not a chain (edges > nodes - 1)');

    % ---- soundness + tightness gap vs the joint LP -----------------------
    max_gap = -inf;   % SIGNED: a negative extreme means UNSOUND, and must
    min_gap =  inf;   % not be hidden by initialising the max at 0.
    fprintf('   %-4s  %-24s  %-24s  gap(width)\n', ...
            'var', 'propagated', 'joint-LP (exact)');
    for i = 1:4
        [lo, hi] = owning_model_interval(results.models, results.scenario, names{i});

        sound_lo = lo <= gt(i, 1) + TOL;
        sound_hi = hi >= gt(i, 2) - TOL;
        [npass, nfail] = tally(sound_lo && sound_hi, npass, nfail, ...
            sprintf(['%s encloses the joint LP ' ...
                     '(got [%.8g, %.8g], exact [%.8g, %.8g])'], ...
                    names{i}, lo, hi, gt(i, 1), gt(i, 2)));

        % EXACT VALUE, not only enclosure. Enclosure alone is satisfied by any
        % over-approximation, so this suite reported 10/10 while the writeback
        % had stopped tightening and x4 came out [20,100] instead of [48,72] --
        % a +56 regression behind a green result. The diamond is all-affine and
        % its joint LP is attained, so the propagated interval must EQUAL it.
        [npass, nfail] = tally(abs(lo - gt(i, 1)) <= TOL && abs(hi - gt(i, 2)) <= TOL, ...
            npass, nfail, ...
            sprintf(['%s EQUALS the joint LP exactly ' ...
                     '(got [%.8g, %.8g], exact [%.8g, %.8g])'], ...
                    names{i}, lo, hi, gt(i, 1), gt(i, 2)));

        gap = (hi - lo) - (gt(i, 2) - gt(i, 1));   % >= 0 iff sound
        max_gap = max(max_gap, gap);
        min_gap = min(min_gap, gap);
        fprintf('   %-4s  [%9.5g, %9.5g]  [%9.5g, %9.5g]  %+.3g\n', ...
                names{i}, lo, hi, gt(i, 1), gt(i, 2), gap);
    end

    % Report BOTH extremes. The previous version accumulated max(0, ...)
    % from a zero start, so a strictly negative gap — a propagated interval
    % TIGHTER than the exact joint LP, i.e. unsound — was reported as a gap
    % of exactly 0, the same number an exact result gives.
    fprintf(['   tightness gap over vars: max %+.3g, min %+.3g ' ...
             '(0 = exact joint LP; min < 0 = UNSOUND)\n'], max_gap, min_gap);
    [npass, nfail] = tally(min_gap >= -TOL, npass, nfail, ...
        sprintf('no propagated marginal is tighter than the joint LP (min gap %+.3g)', ...
                min_gap));
    % The gap must be ZERO, not merely non-negative: this diamond is exact.
    [npass, nfail] = tally(abs(max_gap) <= TOL, npass, nfail, ...
        sprintf('tightness gap is exactly 0 on every variable (max gap %+.3g)', max_gap));
    fprintf('--- test_forest_diamond: %d passed, %d failed ---\n', npass, nfail);
end


function K = cumulative_gains(aff, origin)
%CUMULATIVE_GAINS  Gain from ORIGIN to every symbol, by relaxation to fixpoint.
%   Asserts agreement wherever a symbol is reached twice — on this diamond
%   that IS the consistency of the reconvergent pair (x4 = 3*2*x1 = 2*3*x1).
    K = containers.Map('KeyType', 'char', 'ValueType', 'double');
    K(origin) = 1.0;
    for pass = 1:numel(aff)            % diamond depth <= 3
        for r = 1:numel(aff)
            s = aff(r).source_symbol;
            t = aff(r).target_symbol;
            c = double(aff(r).affine_coeff);
            if ~isKey(K, s), continue; end
            kt = c * K(s);
            if isKey(K, t)
                assert(abs(K(t) - kt) < 1e-9, ...
                    'diamond inconsistent: %s reached with gains %.6g and %.6g', ...
                    t, K(t), kt);
            else
                K(t) = kt;
            end
        end
    end
end


function [lo, hi] = owning_model_interval(models, scenario, name)
%OWNING_MODEL_INTERVAL  Post-writeback interval of symbol NAME, from the model
%   that DECLARES it.
%
%   COMPARE LIKE WITH LIKE. SEAMS picked the owner by largest raw generator
%   magnitude at the dimension. That heuristic is wrong here, and wrong in a
%   direction that hides the answer: writeback CLIPS the target model's set,
%   so after a run the widest copy of a dimension is systematically the one
%   that was NOT written back. The comparison then put a PRE-writeback
%   marginal against a joint-LP ground truth that already includes every
%   native band — two different stages of the same computation.
%
%   The scenario records ownership exactly (uncertainties.model_index), so we
%   use it: one symbol, one declaring model, read after writeback. interval()
%   respects constraint rows; a raw generator-sum width would not.
    lo = NaN; hi = NaN;
    u = scenario.uncertainties(strcmp({scenario.uncertainties.symbol}, name));
    assert(numel(u) == 1, 'symbol %s is not declared exactly once', name);
    mi  = u.model_index;
    dim = u.global_row;
    assert(mi >= 1 && mi <= numel(models), ...
        'symbol %s claims model %d, which does not exist', name, mi);
    Z = models(mi).Z;
    assert(dim <= size(Z.G, 1), ...
        'symbol %s row %d is outside its own model', name, dim);
    iv = interval(Z);
    l  = infimum(iv);
    h  = supremum(iv);
    lo = l(dim);
    hi = h(dim);
end


function [np, nf] = tally(ok, np, nf, name)
    if ok, np = np + 1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf + 1; fprintf('   [FAIL] %s\n', name);
    end
end
