function [npass, nfail] = test_lp_scaling()
%TEST_LP_SCALING  LP scaling (eval_fix/lp_scaling/PREREG.md §4). Every value is
%   HAND-DERIVED before any run (exact rational arithmetic on the corpus's own
%   full-precision coefficient fields, or from the fixture definition); none
%   comes from an LP. Comparison rule (§3): pass only if BOTH
%       |x-y| <= 1e-9*max(1,|y|)   and   |x-y| <= 1e-6*max(|x|,|y|) + 1e-15.
%
%   (1) lp_dim_halfwidth, H5 in isolation: y = 6e-9*xi1 + 3e-9*xi2 with
%       xi1 + xi2 = 0  ->  half-width 3e-9 (the constraint-blind value is 9e-9).
%   (2) lpMarginalRaw (r_e / rho~ path, iFS core), same set: full width 6e-9.
%   (3) compute_attribution_lp (a_e(s) path), H5: G = [1, 6e-9, 3e-9],
%       A = [0 1 1], b = 0, sources {x}, {y}: a_e(x) = 1, a_e(y) = 3e-9.
%   (4) lp_substitute_free, H4 in isolation: variables [x y m e], m and e
%       free; m = 1e-10 x + 1e-10 y, m = 1e-10 x - 1e-10 y, e = m: the second
%       equation of m stays a constraint, so e's half-width is 1e-10.
%   (5) H5 end to end: runScenario on data/fixtures/lp_tiny_contribution.json,
%       delivered_extent(e): r_e = 1 + 3e-9, a_e(x) = 1, a_e(y) = 3e-9.
%   (6) H1 end to end: v2 satellite, delivered_extent(tau_srp):
%       r_e = 3.3720000000158338e-09 and the four a_e(s).
%   (7) H2, H3: delivered_extent(tau_dist), delivered_extent(theta_err).

    npass = 0; nfail = 0;
    fprintf('============ TEST: LP scaling (PREREG.md) ============\n');
    ok = @(x, y) abs(x - y) <= 1e-9 * max(1, abs(y)) && abs(x - y) <= 1e-6 * max(abs(x), abs(y)) + 1e-15;

    % (1)
    S = struct('c', 0, 'G', [6e-9, 3e-9], 'A', [1, 1], 'b', 0);
    [hw, ~, ~, st] = lp_dim_halfwidth(S, 1);
    [npass, nfail] = check(strcmp(st, 'ok') && ok(hw, 3e-9), ...
        sprintf('(1) lp_dim_halfwidth = %.17g (hand 3e-9), %s', hw, st), npass, nfail);

    % (2)
    r = mmscore.adapt.lpMarginalRaw([6e-9, 3e-9], [1, 1], 0, 1);
    [npass, nfail] = check(ok(r, 6e-9), sprintf('(2) lpMarginalRaw full width = %.17g (hand 6e-9)', r), npass, nfail);

    % (3)
    [w, ~, ~, ~, ~, stat] = compute_attribution_lp([1, 6e-9, 3e-9], [0, 1, 1], 0, {1, [2, 3]});
    [npass, nfail] = check(all(stat(:) == 0) && ok(w(1), 1) && ok(w(2), 3e-9), ...
        sprintf('(3) compute_attribution_lp a_e = [%.17g, %.17g] (hand [1, 3e-9])', w(1), w(2)), npass, nfail);

    % (4) columns [x y m e]
    A = [1e-10, 1e-10, -1, 0; 1e-10, -1e-10, -1, 0; 0, 0, 1, -1];
    [wx, off, Ax, bx, sst] = lp_substitute_free([0 0 0 1], 0, A, [0; 0; 0], [false false true true]);
    hw4 = NaN;
    if strcmp(sst, 'ok')
        [As, bs] = lp_scale_rows(Ax, bx); [ws, s] = lp_scale_objective(wx(:));
        o = optimoptions('linprog', 'Display', 'none');
        [~, f1, e1] = linprog( ws, [], [], As, bs, -ones(2,1), ones(2,1), o);
        [~, f2, e2] = linprog(-ws, [], [], As, bs, -ones(2,1), ones(2,1), o);
        if e1 == 1 && e2 == 1, hw4 = (-f2 - f1) * s / 2; end
    end
    [npass, nfail] = check(strcmp(sst, 'ok') && size(Ax, 1) == 1 && off == 0 && ok(hw4, 1e-10), ...
        sprintf('(4) joint unknown: %d constraint row(s) kept, half-width %.17g (hand 1e-10)', size(Ax, 1), hw4), npass, nfail);

    % (5)
    fx = fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'lp_tiny_contribution.json');
    res = mmscore.prop.runScenario(fx, 'fixture_lp_tiny_contribution', ...
        struct('verbose', false, 'stop_on_error', true, 'scoping_rule', scoping_rule({})));
    [re, per] = delivered_extent(res, 'e');
    ax = contrib(per, 'x'); ay = contrib(per, 'y');
    [npass, nfail] = check(ok(re, 1 + 3e-9) && ok(ax, 1) && ok(ay, 3e-9), ...
        sprintf('(5) H5: r_e = %.17g (hand 1.000000003), a_e(x) = %.17g, a_e(y) = %.17g (hand 3e-9)', re, ax, ay), npass, nfail);

    % (6), (7)
    doms = mmscore.io.corpus(); d = doms(strcmp({doms.name}, 'satellite'));
    res = mmscore.prop.runScenario(fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', d.json_file), ...
        d.scenario_id, make_run_opts(d));
    [re, per] = delivered_extent(res, 'tau_srp');
    H = {'d_cp_cg', 2.1599999999854424e-09; 'A_ram', 5.759999999685453e-10; ...
         'q_refl', 5.4000000006184581e-10; 'P_srp', 9.6000000000000082e-11};
    good = ok(re, 3.3720000000158338e-09); msg = sprintf('r_e = %.17g', re);
    for k = 1:size(H, 1)
        a = contrib(per, H{k, 1}); good = good && ok(a, H{k, 2});
        msg = sprintf('%s, a_e(%s) = %.17g', msg, H{k, 1}, a);
    end
    [npass, nfail] = check(good, ['(6) H1 tau_srp: ' msg], npass, nfail);
    re2 = delivered_extent(res, 'tau_dist');
    [npass, nfail] = check(ok(re2, 5.473920207795762e-07), sprintf('(7a) H2 tau_dist r_e = %.17g (hand 5.473920207795762e-07)', re2), npass, nfail);
    re3 = delivered_extent(res, 'theta_err');
    [npass, nfail] = check(ok(re3, 1.1429314213422699), sprintf('(7b) H3 theta_err r_e = %.17g (hand 1.1429314213422699)', re3), npass, nfail);

    fprintf('--- test_lp_scaling: %d passed, %d failed ---\n', npass, nfail);
end

function a = contrib(per, s)
    a = NaN;
    for j = 1:numel(per)
        if strcmp(per(j).source, s), a = per(j).contribution; return; end
    end
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s\n', msg); end
end
