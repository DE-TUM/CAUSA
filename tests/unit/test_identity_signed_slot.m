function test_identity_signed_slot()
%TEST_IDENTITY_SIGNED_SLOT  Stage A2b -- a signed argument slot for `identity`.
%
%   NO correlations are declared in these fixtures. The signed argument slot
%   and the correlation construct are separate things, and this test isolates
%   the first from the second.
%
%   Before A2b, `build_relation_dispatch` pinned F(tgt,src) = 1.0 for every
%   argument slot of an `identity` relation, so `z = x - y` propagated as
%   `z = x + y`. The parsed coefficients reached only the trace-model
%   constraint row, never the compound forward map that r_e is read from.
%
%   Expected, for unit sources x and y:
%       z = x - y     ->  r_e = |+1| + |-1| = 2
%       z = x - 2*y   ->  r_e = |+1| + |-2| = 3

    here = fileparts(mfilename('fullpath'));
    root = fileparts(here);
    json_path = fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'identity_signed_fixtures.json');
    assert(exist(json_path, 'file') == 2, 'fixture file missing: %s', json_path);

    % scenario_id, expression, r_e, a(x), a(y)
    EXPECTED = {
        'ident_minus_unit', 'z = x - y',   2, 1, 1
        'ident_minus_two',  'z = x - 2*y', 3, 1, 2
    };

    TOL = 1e-9;
    npass = 0; nfail = 0;

    fprintf('\n%-20s %-14s %8s %8s %8s %8s\n', ...
        'fixture', 'expression', 'r_e', 'a(x)', 'a(y)', 'sum-r');
    fprintf('%s\n', repmat('-', 1, 70));

    for k = 1:size(EXPECTED, 1)
        sid    = EXPECTED{k, 1};
        expr   = EXPECTED{k, 2};
        exp_re = EXPECTED{k, 3};
        exp_ax = EXPECTED{k, 4};
        exp_ay = EXPECTED{k, 5};

        opts = struct('verbose', false, 'forward_symbol', 'x', 'query_symbol', 'z');
        res  = mmscore.prop.runScenario(json_path, sid, opts);

        [re, per] = delivered_extent(res, 'z');
        ax = contrib(per, 'x');
        ay = contrib(per, 'y');

        fprintf('%-20s %-14s %8.4g %8.4g %8.4g %8.4g\n', ...
            sid, expr, re, ax, ay, (ax + ay) - re);

        [npass, nfail] = check(npass, nfail, sid, 'r_e',  re, exp_re, TOL);
        [npass, nfail] = check(npass, nfail, sid, 'a(x)', ax, exp_ax, TOL);
        [npass, nfail] = check(npass, nfail, sid, 'a(y)', ay, exp_ay, TOL);
    end

    % ---- the parser itself, on the shapes it must and must not read ----
    fprintf('\n-- parse_sum_expression acceptance --\n');
    syms = {'x', 'y', 'z'};
    cases = {
        'z = x - y',     true,  [1 -1]
        'z = x - 2*y',   true,  [1 -2]
        'z = x - 2y',    true,  [1 -2]
        'z = x + y',     true,  [1  1]
        'z = 3*x + y',   true,  [3  1]
        'z = x*y',       false, []
        'z = x / y',     false, []
        'z = x^2 + y',   false, []
        'z = x + 3',     false, []
    };
    for i = 1:size(cases, 1)
        ex   = cases{i, 1};
        want = cases{i, 2};
        wc   = cases{i, 3};
        rel = struct('expression', ex, 'target_symbol', 'z', ...
                     'source_symbol', 'x', 'upr_type', 'identity', ...
                     'id', 'T', 'from_element_id', 'e1', 'to_element_id', 'e3');
        Z = conZonotope(zeros(3,1), eye(3));
        [~, ~, ~, nt] = build_relation_dispatch(rel, Z, Z, syms, zeros(3,1));
        got = isfield(nt, 'identity_sum') && ~isempty(nt.identity_sum);
        ok = (got == want);
        detail = '';
        if got && ~isempty(wc)
            ok = ok && numel(nt.identity_sum.coeffs) == numel(wc) && ...
                 all(abs(nt.identity_sum.coeffs - wc) <= TOL);
            detail = sprintf(' coeffs=[%s]', ...
                strjoin(arrayfun(@(v) sprintf('%g', v), ...
                    nt.identity_sum.coeffs, 'UniformOutput', false), ','));
        end
        if ok
            npass = npass + 1;
            fprintf('  ok   %-14s parses=%d%s\n', ex, got, detail);
        else
            nfail = nfail + 1;
            fprintf('  FAIL %-14s parses=%d (expected %d)%s\n', ex, got, want, detail);
        end
    end

    fprintf('\n---- test_identity_signed_slot: %d passed, %d failed ----\n', npass, nfail);
    if nfail > 0
        error('test_identity_signed_slot:Failed', '%d assertion(s) failed', nfail);
    end
end

function v = contrib(per, name)
    v = NaN;
    for i = 1:numel(per)
        if strcmp(per(i).source, name)
            v = per(i).contribution;
            return;
        end
    end
end

function [npass, nfail] = check(npass, nfail, sid, what, got, want, tol)
    if abs(got - want) <= tol
        npass = npass + 1;
    else
        nfail = nfail + 1;
        fprintf('  FAIL %s: %s = %.17g, expected %.17g\n', sid, what, got, want);
    end
end
