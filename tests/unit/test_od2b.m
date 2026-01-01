function [npass, nfail] = test_od2b()
%TEST_OD2B  OD2b: an empty or undecided set is never a number, never the L1
%   bound, never a point (eval_fix/od2b/PREREG.md §2). Hand-written cases,
%   written before the change; each must fail before it and pass after.
%   (1) F32  scope_magnitude on A = [0 0], b = 1 -> NaN, 'empty'; b = 0 -> L1
%   (2) F33  scope_magnitude, half-width 5e-13 -> 5e-13, not 0
%       C1   lp_dim_halfwidth, half-width 5e-13 -> 5e-13, not 0
%   (3) C2   lpMarginal of an empty set -> NaN
%   (4) C4   scope_magnitude / delivered_extent with a forced LP error -> NaN,
%            status 'lp_error' (not the L1 bound)
%   (5) C6a  constraintBased_cs whose safe part is empty -> a set CORA decides
%            empty, not a point at the origin
%   (6) §1.3 retained_extent with one 'empty' edge and one defined edge -> NaN
%   (7) C8   mcAttribution on an infeasible system -> NaN contributions
%   (8) F34  a8_resolves with NaN prop0 -> NaN; a8_pick_by on all-NaN -> ''
%   (9) C6c  parametric_cs on disjoint inputs -> CORA-empty, not the origin
%   (10) C6d isEmptyCompat(point 5) is false; constraintBased_cs keeps the
%            point 5 as its safe part (not relocated to 0)

    npass = 0; nfail = 0;
    fprintf('============ TEST: OD2b ============\n');
    cleanup = onCleanup(@() mmscore.adapt.testHook()); %#ok<NASGU>   % clear hooks on exit

    % (1)
    m1 = scope_magnitude([0.1 0], struct('row', 1, 'A', [0 0], 'b', 1));
    m0 = scope_magnitude([0.1 0], struct('row', 1, 'A', [0 0], 'b', 0));
    ok = isnan(m1.exact) && isfield(m1, 'status') && strcmp(m1.status, 'empty') && abs(m0.exact - 0.1) < 1e-15;
    [npass, nfail] = check(ok, sprintf('(1) F32: 0*xi=1 -> %g (%s); 0*xi=0 -> %g', m1.exact, sget(m1), m0.exact), npass, nfail);

    % (2)
    m2 = scope_magnitude([5e-13 0], struct('row', 1));
    [hw, ~, ~, st] = lp_dim_halfwidth(struct('c', 0, 'G', [5e-13 0], 'A', [0 1], 'b', 0), 1);
    ok = m2.exact == 5e-13 && strcmp(st, 'ok') && abs(hw - 5e-13) <= 1e-9 * 5e-13;
    [npass, nfail] = check(ok, sprintf('(2) F33/C1: 5e-13 -> scope %g, lp_dim %g', m2.exact, hw), npass, nfail);

    % (3)
    Ze = mmscore.adapt.toCZ(0, [1 0], [1 0], 2);          % xi1 = 2: empty
    r3 = mmscore.adapt.lpMarginal(Ze, 1);
    [npass, nfail] = check(isnan(r3), sprintf('(3) C2: lpMarginal(empty) = %g (expect NaN)', r3), npass, nfail);

    % (4)
    mmscore.adapt.testHook('force_lp_error', true);
    m4 = scope_magnitude([1 1], struct('row', 1, 'A', [1 -1], 'b', 0));
    fx = fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'lp_tiny_contribution.json');
    mmscore.adapt.testHook('force_lp_error', false);
    res = mmscore.prop.runScenario(fx, 'fixture_lp_tiny_contribution', ...
        struct('verbose', false, 'stop_on_error', true, 'scoping_rule', scoping_rule({})));
    syms = res.scenario.symbols; e4 = '';
    for k = 1:numel(syms)
        [~, ~, inf0] = delivered_extent(res, syms{k});
        if isfield(inf0, 'constrained') && inf0.constrained, e4 = syms{k}; break; end
    end
    r4 = 0; st4 = '';
    if ~isempty(e4)
        mmscore.adapt.testHook('force_lp_error', true);
        [r4, ~, inf4] = delivered_extent(res, e4);
        mmscore.adapt.testHook('force_lp_error', false);
        if isfield(inf4, 'status'), st4 = inf4.status; end
    end
    ok = isnan(m4.exact) && strcmp(sget(m4), 'lp_error') && ~isempty(e4) && isnan(r4) && strcmp(st4, 'lp_error');
    [npass, nfail] = check(ok, sprintf('(4) C4: scope %g (%s); delivered_extent(%s) %g (%s)', ...
        m4.exact, sget(m4), e4, r4, st4), npass, nfail);

    % (5) interval [9, 11] against d <= 5: the safe part is empty
    ZB = conZonotope(10, 1); ZC = conZonotope(10, 1);
    Ys = CS_Types.constraintBased_cs(ZB, ZC, 5, 1, 0);
    e5 = false; try, e5 = representsa(Ys, 'emptySet'); catch, end
    [npass, nfail] = check(e5, sprintf('(5) C6a: empty safe split -> CORA empty = %d (old: a point at the origin)', e5), npass, nfail);

    % (6)
    ed = @(src, x, st, ts) struct('target_id', 't', 'blocked', false, 'source_id', src, 'timestamp', ts, ...
        'scope_magnitude', struct('exact', x, 'naive', 0, 'passthrough', false, 'status', st));
    R6 = struct('graph', struct('edges', {{ed('a', 2, 'ok', 1), ed('b', NaN, 'empty', 2)}}));
    [r6, i6] = retained_extent(R6, 't');
    st6 = ''; if isfield(i6, 'status'), st6 = i6.status; end
    [npass, nfail] = check(isnan(r6) && strcmp(st6, 'empty'), ...
        sprintf('(6) retained_extent with an empty edge = %g (%s) (expect NaN, empty)', r6, st6), npass, nfail);

    % (7)
    out = mmscore.eval.mcAttribution(struct('G', [1 1], 'A', [1 0], 'b', 2, 'col_groups', {{1, 2}}, 'd', 1), 100, 1);
    [npass, nfail] = check(all(isnan(out.contrib)), sprintf('(7) C8: infeasible -> contrib [%s]', num2str(out.contrib)), npass, nfail);

    % (8)
    ok8 = false; msg8 = 'a8_resolves / a8_pick_by missing';
    if exist('a8_resolves', 'file') == 2 && exist('a8_pick_by', 'file') == 2
        t8 = a8_resolves('s1', {'s1', 's2'}, [NaN 1], 2, 0);
        p8 = a8_pick_by([NaN NaN], {'s1', 's2'});
        ok8 = isnan(t8) && isempty(p8);
        msg8 = sprintf('resolves(NaN) = %g, pick_by(all NaN) = ''%s''', t8, p8);
    end
    [npass, nfail] = check(ok8, ['(8) F34: ' msg8], npass, nfail);

    % (9) C6c: disjoint inputs (0 +- 1 vs 100 +- 1). The intersection is
    % empty; the old code returned the origin point (via 443 and the
    % distance heuristic at 466), the new one a set CORA decides empty.
    Zs9 = CS_Types.parametric_cs(conZonotope(100, 1), conZonotope(0, 1), 1, 0);
    e9 = false; try, e9 = representsa(Zs9, 'emptySet'); catch, end
    [npass, nfail] = check(e9, sprintf('(9) C6c/C6a: disjoint parametric_cs -> CORA empty = %d', e9), npass, nfail);

    % (10) C6d: a point is not empty and is not moved to the origin
    P = conZonotope(5, zeros(1, 0));
    ie = CS_Types.isEmptyCompat(P);
    Ys10 = CS_Types.constraintBased_cs(P, P, 10, 1, 0);
    c10 = NaN; try, c10 = center(Ys10); catch, end
    [npass, nfail] = check(~ie && isscalar(c10) && c10 == 5, ...
        sprintf('(10) C6d: isEmptyCompat(point 5) = %d; safe part of point 5 under d <= 10 has centre %g (expect 0, 5)', ie, c10), npass, nfail);

    fprintf('--- test_od2b: %d passed, %d failed ---\n', npass, nfail);
end

function s = sget(m)
    s = ''; if isfield(m, 'status'), s = m.status; end
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s\n', msg); end
end
