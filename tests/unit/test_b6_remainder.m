function [npass, nfail] = test_b6_remainder()
%TEST_B6_REMAINDER  OD2b amendment B6 (eval_fix/od2b/PREREG.md), written before
%   the code. Hand-derived ranges are in the fixtures' descriptions.
%   (1) hinge with its kink AT the operating point (b6_hinge_kink): the
%       remainder is an outward-rounded interval bound ('interval'), it covers
%       the true g - linear (>= 0.5), and the propagated image of y (z_ref)
%       contains the true range [5, 6]
%   (2) zero slope (b6_zero_slope): dy/dx = 0 is ACCEPTED (no error, not 1,
%       method 'jacobian'); the image of y contains [9, 11]
%   (3) the corner-screen counterexample (b6_screen_counterexample):
%       sin(2*pi*x)^2 gets a remainder >= 1 (the screen said 0); the image of y
%       contains [0, 1]
%   (4) the pre-registered inflation delta = 1e-12 * M (phase2 DESIGN safeguard
%       1) is applied to the remainder: rinfo.lo <= lo_raw - delta, hi >= hi_raw + delta
%   (5) outward rounding (oiv): 0.1 + 0.2 encloses the exact sum of the double
%       inputs and 3/10, strictly (exact decimal check); max/min exact
%   (6) the unit placeholder in affine_params is a loud error (unreached on the
%       27 subjects); the leading-coefficient placeholder writes a census line
%   (7) labels: y is in results.guarantee.nonlinear_upstream in (1)-(3)

    npass = 0; nfail = 0;
    fprintf('============ TEST: OD2b B6 remainder ============\n');
    R = mmscore.repoRoot();
    ro = struct('verbose', false, 'stop_on_error', true, 'scoping_rule', scoping_rule({}));

    % (1)
    r1 = mmscore.prop.runScenario(fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'b6_hinge_kink.json'), 'fixture_b6_hinge_kink', ro);
    [n1, I1] = rel_info(r1, 'H1', 'y');
    ok = strcmp(n1.remainder_info.method, 'interval') && n1.remainder >= 0.5 && I1(1) <= 5 && I1(2) >= 6;
    [npass, nfail] = check(ok, sprintf('(1) hinge: method %s, r = %g, image of y [%g, %g] (true [5, 6])', ...
        n1.remainder_info.method, n1.remainder, I1(1), I1(2)), npass, nfail);

    % (2)
    r2 = []; err2 = '';
    try, r2 = mmscore.prop.runScenario(fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'b6_zero_slope.json'), 'fixture_b6_zero_slope', ro);
    catch ME, err2 = ME.identifier; end
    ok = false; msg = sprintf('(2) zero slope: run failed (%s)', err2);
    if ~isempty(r2)
        [n2x, ~] = rel_info(r2, 'Z_X', 'y'); [~, I2] = rel_info(r2, 'Z_H', 'y');
        ok = n2x.alpha == 0 && strcmp(n2x.alpha_source, 'jacobian') && I2(1) <= 9 && I2(2) >= 11;
        msg = sprintf('(2) zero slope: alpha(x) = %g (%s), image of y [%g, %g] (true [9, 11])', ...
            n2x.alpha, n2x.alpha_source, I2(1), I2(2));
    end
    [npass, nfail] = check(ok, msg, npass, nfail);

    % (3)
    r3 = []; err3 = '';
    try, r3 = mmscore.prop.runScenario(fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'b6_screen_counterexample.json'), 'fixture_b6_screen_counterexample', ro);
    catch ME, err3 = ME.identifier; end
    ok = false; msg = sprintf('(3) screen counterexample: run failed (%s)', err3);
    if ~isempty(r3)
        [n3, I3] = rel_info(r3, 'S1', 'y');
        ok = n3.remainder >= 1 && I3(1) <= 0 && I3(2) >= 1;
        msg = sprintf('(3) sin(2*pi*x)^2: r = %g (%s), image of y [%g, %g] (true [0, 1])', ...
            n3.remainder, n3.remainder_info.method, I3(1), I3(2));
    end
    [npass, nfail] = check(ok, msg, npass, nfail);

    % (4)
    ri = n1.remainder_info;
    ok = isfield(ri, 'lo_raw') && isfield(ri, 'delta') && ri.delta > 0 ...
        && ri.lo <= ri.lo_raw - ri.delta && ri.hi >= ri.hi_raw + ri.delta && n1.remainder >= max(abs(ri.lo), abs(ri.hi));
    [npass, nfail] = check(ok, sprintf('(4) inflation: delta = %g, [%g, %g] -> [%g, %g]', ...
        getf(ri, 'delta'), getf(ri, 'lo_raw'), getf(ri, 'hi_raw'), getf(ri, 'lo'), getf(ri, 'hi')), npass, nfail);

    % (5)
    % the enclosed quantity is the EXACT sum of the two double inputs (B6.6),
    % checked in exact decimal arithmetic; 3/10 lies inside as well
    s = oiv(0.1) + oiv(0.2);
    BD = @(x) java.math.BigDecimal(x);
    ex = BD(0.1).add(BD(0.2));
    tenth3 = java.math.BigDecimal('0.3');
    ok = BD(s.lo).compareTo(ex) < 0 && BD(s.hi).compareTo(ex) > 0 ...
        && BD(s.lo).compareTo(tenth3) < 0 && BD(s.hi).compareTo(tenth3) > 0;
    m = max(oiv(4, 6), 5); n = min(oiv(4, 6), 5);
    ok = ok && m.lo == 5 && m.hi == 6 && n.lo == 4 && n.hi == 5;
    [npass, nfail] = check(ok, sprintf('(5) oiv: 0.1+0.2 in [%.17g, %.17g]; max([4,6],5) = [%g, %g]; min = [%g, %g]', ...
        s.lo, s.hi, m.lo, m.hi, n.lo, n.hi), npass, nfail);

    % (6)
    ok6a = false;
    try
        sc = load_mms_scenario(fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'b6_hinge_kink.json'), 'fixture_b6_hinge_kink');
        rel = sc.relations(1); rel.upr_type = 'affine'; rel.affine_coeff = []; rel.expression = 'y = ';
        build_relation_dispatch(rel, sc.uncertainties(1).Z, sc.uncertainties(2).Z, sc.symbols, ones(numel(sc.symbols), 1));
    catch ME
        ok6a = strcmp(ME.identifier, 'mmscore:dispatch:unitPlaceholder');
    end
    f = [tempname '.csv']; setenv('MMSCORE_CATCH_LOG', f);
    [a6, i6] = compute_coupling_alpha(struct('expression', 'y = 0.38 * 15 + (-2.13)', 'source_symbol', 'x'), [5; 5], {'x', 'y'}, 1);
    setenv('MMSCORE_CATCH_LOG', '');
    txt = ''; if exist(f, 'file') == 2, txt = fileread(f); delete(f); end
    ok6b = abs(a6 - 0.38) < 1e-15 && strcmp(i6.method, 'leading_coeff') && contains(txt, 'placeholder:leading_coeff');
    [npass, nfail] = check(ok6a && ok6b, sprintf('(6) affine_params unit placeholder loud = %d; leading_coeff census line = %d', ...
        ok6a, ok6b), npass, nfail);

    % (7)
    C = {r1, r2, r3}; C = C(~cellfun(@isempty, C));
    ok = all(cellfun(@(r) isfield(r.guarantee, 'nonlinear_upstream') && ismember('y', r.guarantee.nonlinear_upstream), C));
    [npass, nfail] = check(ok && ~isempty(r2) && ~isempty(r3), '(7) y labelled nonlinear_upstream in (1)-(3)', npass, nfail);

    fprintf('--- test_b6_remainder: %d passed, %d failed ---\n', npass, nfail);
end

function [n, I] = rel_info(res, rid, sym)
% the dispatch notes of relation RID and the interval of SYM in its z_ref,
% with SYM's OWN generator columns removed: the image the relation DELIVERS
% (linear part + remainder column), not SYM's declared band, so the enclosure
% check cannot pass by the band alone
    j = find(strcmp({res.relations.id}, rid), 1);
    n = res.relations(j).notes;
    Z = res.relations(j).result;
    d = find(strcmp(res.scenario.symbols, sym), 1);
    I = [-inf, inf];
    try
        U = res.scenario.uncertainties; k = find(strcmp({U.symbol}, sym), 1);
        G = Z.G; cr = U(k).generator_columns; G(d, cr(1):cr(2)) = 0;
        Z = struct('c', Z.c, 'G', G, 'A', Z.A, 'b', Z.b);
        A = []; b = []; try, A = Z.A; b = Z.b; catch, end
        if isempty(A) || size(A, 1) == 0
            hw = sum(abs(Z.G(d, :))); I = Z.c(d) + [-hw, hw];
        else
            [~, lo, hi, st] = lp_dim_halfwidth(struct('c', Z.c, 'G', Z.G, 'A', A, 'b', b), d);
            if strcmp(st, 'ok'), I = [lo, hi]; end
        end
    catch
    end
end

function v = getf(s, f)
    v = NaN; if isfield(s, f), v = s.(f); end
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s\n', msg); end
end
