function test_correlations()
%TEST_CORRELATIONS  Stage A2 -- the hand-derived correlation fixture table.
%
%   The expected values in EXPECTED below are derived by hand in
%   SEMANTICS.md section 11 and in the Stream A brief. They are NOT read
%   back from an implementation run. If the implementation disagrees with any
%   row, this test fails and the row stands; the table is not adjusted.
%
%   F3 and F5 are additionally checked by RENEWED PROPAGATION rather than by
%   the prediction formula alone: removing one of two perfectly
%   anti-correlated sources must RAISE the arriving extent, which no
%   subtractive prediction can express.

    here = fileparts(mfilename('fullpath'));
    root = fileparts(here);
    json_path = fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'correlation_fixtures.json');
    assert(exist(json_path, 'file') == 2, 'fixture file missing: %s', json_path);

    % scenario_id, r_e, a(x), a(y), r_e after removing x, prediction, pred_exact
    EXPECTED = {
        'corr_F1_sum_rho0',      2, 1, 1, 1,  1, true
        'corr_F2_sum_rho1_pos',  2, 1, 1, 1,  1, true
        'corr_F3_sum_rho1_neg',  0, 1, 1, 1, -1, false
        'corr_F4_diff_rho05',    1, 1, 1, 1,  0, false
        'corr_F5_diff_rho1_pos', 0, 1, 1, 1, -1, false
    };

    TOL = 1e-9;
    npass = 0; nfail = 0;

    fprintf('\n%-24s %8s %8s %8s %8s %10s %10s %8s\n', ...
        'fixture', 'r_e', 'a(x)', 'a(y)', 'sum-r', 'remove-x', 'predicted', 'L1==a');
    fprintf('%s\n', repmat('-', 1, 92));

    for k = 1:size(EXPECTED, 1)
        sid       = EXPECTED{k, 1};
        exp_re    = EXPECTED{k, 2};
        exp_ax    = EXPECTED{k, 3};
        exp_ay    = EXPECTED{k, 4};
        exp_rmx   = EXPECTED{k, 5};
        exp_pred  = EXPECTED{k, 6};
        exp_exact = EXPECTED{k, 7};

        opts = struct('verbose', false, 'forward_symbol', 'x', 'query_symbol', 'z');
        res = mmscore.prop.runScenario(json_path, sid, opts);

        [re, per] = delivered_extent(res, 'z');
        [~, ~, w, inp] = query_backward_weighted(res, 'z');

        ax = contrib(per, 'x');
        ay = contrib(per, 'y');

        % coefficient-based (L1) reading per source, over that source's columns
        l1 = containers.Map();
        for si = 1:numel(w)
            cols = inp.col_groups{si};
            if isempty(cols)
                l1(w(si).source) = 0;
            else
                l1(w(si).source) = sum(abs(inp.G(inp.d, cols)));
            end
        end
        l1x = l1('x'); l1y = l1('y');
        l1_matches = abs(l1x - ax) <= TOL && abs(l1y - ay) <= TOL;

        % ---- renewed propagation with x removed entirely ----
        re_rm = repropagate_without(json_path, sid, opts, 'x');

        pred = re - ax;

        fprintf('%-24s %8.4g %8.4g %8.4g %8.4g %10.4g %10.4g %8d\n', ...
            sid, re, ax, ay, (ax + ay) - re, re_rm, pred, double(l1_matches));

        [npass, nfail] = check(npass, nfail, sid, 'r_e',        re,    exp_re,   TOL);
        [npass, nfail] = check(npass, nfail, sid, 'a(x)',       ax,    exp_ax,   TOL);
        [npass, nfail] = check(npass, nfail, sid, 'a(y)',       ay,    exp_ay,   TOL);
        [npass, nfail] = check(npass, nfail, sid, 'remove-x',   re_rm, exp_rmx,  TOL);
        [npass, nfail] = check(npass, nfail, sid, 'prediction', pred,  exp_pred, TOL);

        % subadditivity: sum a >= r_e always; STRICT for F3..F5
        if (ax + ay) >= re - TOL
            npass = npass + 1;
        else
            nfail = nfail + 1;
            fprintf('  FAIL %s: sum a = %.17g < r_e = %.17g\n', sid, ax + ay, re);
        end
        strict_expected = ~exp_exact;
        is_strict = (ax + ay) > re + TOL;
        if is_strict == strict_expected
            npass = npass + 1;
        else
            nfail = nfail + 1;
            fprintf('  FAIL %s: strictness of sum a > r_e is %d, expected %d\n', ...
                sid, is_strict, strict_expected);
        end

        % the construct preserves marginals, so L1 and constraint-aware
        % attribution must coincide under this kind of coupling
        if l1_matches
            npass = npass + 1;
        else
            nfail = nfail + 1;
            fprintf('  FAIL %s: L1 (%.17g, %.17g) differs from a (%.17g, %.17g)\n', ...
                sid, l1x, l1y, ax, ay);
        end

        % prediction exactness flag
        pred_is_exact = abs(pred - re_rm) <= TOL;
        if pred_is_exact == exp_exact
            npass = npass + 1;
        else
            nfail = nfail + 1;
            fprintf('  FAIL %s: prediction exact = %d, expected %d (pred %.17g vs actual %.17g)\n', ...
                sid, pred_is_exact, exp_exact, pred, re_rm);
        end
    end

    % ---- F3 and F5: removal must RAISE the extent, by propagation ----
    fprintf('\n-- renewed-propagation check: removal raises r_e --\n');
    hard = {'corr_F3_sum_rho1_neg', 'corr_F5_diff_rho1_pos'};
    for hi = 1:numel(hard)
        sid  = hard{hi};
        opts = struct('verbose', false, 'forward_symbol', 'x', 'query_symbol', 'z');
        res  = mmscore.prop.runScenario(json_path, sid, opts);
        re0  = delivered_extent(res, 'z');
        re1  = repropagate_without(json_path, sid, opts, 'x');
        % EXACT values, derived by hand from the fixture before running. Both
        % fixtures declare x, y in [-1,1] and rho = 1, so the shared factor
        % determines both sources outright: F3 has sign = -1 with z = x + y, so
        % x = xi and y = -xi and z = xi - xi = 0; F5 has sign = +1 with
        % z = x - y, so x = y = xi and again z = 0. r_e is a HALF-width, so
        %   re0 = 0  on both.
        % repropagate_without zeroes x's generator ROW and keeps the correlation
        % columns, so x loses its width while y stays tied to the factor:
        % F3 gives z = 0 + (-xi) and F5 gives z = 0 - xi, both of half-width 1.
        %   re1 = 1  on both.
        % Asserting only re1 > re0 would pass for any widening whatsoever and
        % would not notice the factor binding the wrong partner.
        ok   = re1 > re0 + TOL ...
               && abs(re0 - 0) <= TOL && abs(re1 - 1) <= 1e-9;
        fprintf('  %-24s r_e %.4g -> %.4g  raised: %d (expect 0 -> 1)\n', ...
            sid, re0, re1, ok);
        if ok
            npass = npass + 1;
        else
            nfail = nfail + 1;
            fprintf('  FAIL %s: removal did not raise r_e (%.17g -> %.17g)\n', ...
                sid, re0, re1);
        end
    end

    % ---- loader validation ----
    fprintf('\n-- loader validation --\n');
    [npass, nfail] = expect_error(npass, nfail, json_path, ...
        'rho', 1.5, 'CorrelationRho', 'rho > 1');
    [npass, nfail] = expect_error(npass, nfail, json_path, ...
        'rho', -0.1, 'CorrelationRho', 'rho < 0');
    [npass, nfail] = expect_error(npass, nfail, json_path, ...
        'sign', 0, 'CorrelationSign', 'sign not +/-1');
    [npass, nfail] = expect_error(npass, nfail, json_path, ...
        'sources', {{'x'; 'nope'}}, 'CorrelationUnknownSource', 'unknown source');

    fprintf('\n---- test_correlations: %d passed, %d failed ----\n', npass, nfail);
    if nfail > 0
        error('test_correlations:Failed', '%d assertion(s) failed', nfail);
    end
end

% ===================== helpers =====================

function v = contrib(per, name)
    v = NaN;
    for i = 1:numel(per)
        if strcmp(per(i).source, name)
            v = per(i).contribution;
            return;
        end
    end
end

function re = repropagate_without(json_path, sid, opts, symbol)
%REPROPAGATE_WITHOUT  Zero the named source generator row and propagate again.
%   The source COLUMNS remain in place, so any correlation row referring to
%   them is untouched -- which is the point: an anti-correlated partner is
%   still tied to a factor that no longer carries any of this source width.
    sc = load_mms_scenario(json_path, sid);
    unc = sc.uncertainties;
    for j = 1:numel(unc)
        if strcmp(unc(j).symbol, symbol)
            unc(j).Z.G(unc(j).global_row, :) = 0;
        end
    end
    o = opts;
    o.uncertainty_override = unc;
    res = mmscore.prop.runScenario(json_path, sid, o);
    re = delivered_extent(res, 'z');
end

function [npass, nfail] = check(npass, nfail, sid, what, got, want, tol)
    if abs(got - want) <= tol
        npass = npass + 1;
    else
        nfail = nfail + 1;
        fprintf('  FAIL %s: %s = %.17g, expected %.17g\n', sid, what, got, want);
    end
end

function [npass, nfail] = expect_error(npass, nfail, json_path, fname, fval, tag, label)
%EXPECT_ERROR  Mutate one correlation field in a scratch copy and expect a throw.
    raw = jsondecode(fileread(json_path));
    entry = raw(1);
    if iscell(fval) && numel(fval) == 1
        entry.correlations(1).(fname) = fval{1};
    else
        entry.correlations(1).(fname) = fval;
    end
    tmp = [tempname, '.json'];
    fid = fopen(tmp, 'w');
    fprintf(fid, '%s', jsonencode(entry));
    fclose(fid);
    c = onCleanup(@() delete(tmp)); %#ok<NASGU>
    try
        load_mms_scenario(tmp, entry.scenario_id);
        nfail = nfail + 1;
        fprintf('  FAIL validation: %s did not raise\n', label);
    catch ME
        if contains(ME.identifier, tag)
            npass = npass + 1;
            fprintf('  ok   %-22s -> %s\n', label, ME.identifier);
        else
            nfail = nfail + 1;
            fprintf('  FAIL validation: %s raised %s, expected *%s\n', ...
                label, ME.identifier, tag);
        end
    end
end
