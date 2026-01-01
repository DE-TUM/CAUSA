function [npass, nfail] = test_od2b_solver_failed()
%TEST_OD2B_SOLVER_FAILED  OD2b C3 (eval_fix/od2b/PREREG.md §1.1): a writeback
%   whose extent the solver could not decide carries 'solver_failed', never
%   'empty', and no empty / infeasible count includes it. Written before the
%   change. Uses the test-only hook 'force_writeback_status', which overrides
%   lp_dim_halfwidth's status inside andSelective (off by default).
%   (1) control: every writeback 'ok', results.guarantee.undecided empty
%   (2) forced 'solver_fail': the writeback carries 'solver_failed', its target
%       is in results.guarantee.undecided, and undecided_relabel maps an
%       'empty' / 'infeasible' status there to 'solver_failed'
%   (3) forced 'infeasible' (a decided empty set): the writeback carries
%       'empty', nothing is undecided, and 'empty' stays 'empty'

    npass = 0; nfail = 0;
    fprintf('============ TEST: OD2b solver_failed ============\n');
    cleanup = onCleanup(@() mmscore.adapt.testHook()); %#ok<NASGU>
    fx = fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'lp_tiny_contribution.json');
    ro = struct('verbose', false, 'stop_on_error', true, 'scoping_rule', scoping_rule({}));

    % (1)
    mmscore.adapt.testHook();
    r1 = mmscore.prop.runScenario(fx, 'fixture_lp_tiny_contribution', ro);
    w1 = wb_status(r1);
    ok = ~isempty(w1) && all(strcmp(w1, 'ok')) && isfield(r1.guarantee, 'undecided') && isempty(r1.guarantee.undecided);
    [npass, nfail] = check(ok, sprintf('(1) control: writebacks {%s}, undecided {%s}', strjoin(w1, ','), ...
        strjoin(getu(r1), ',')), npass, nfail);

    % (2)
    mmscore.adapt.testHook('force_writeback_status', 'solver_fail');
    r2 = mmscore.prop.runScenario(fx, 'fixture_lp_tiny_contribution', ro);
    mmscore.adapt.testHook();
    w2 = wb_status(r2); u2 = getu(r2);
    tgt = ''; k = find(strcmp(w2, 'solver_failed'), 1);
    if ~isempty(k), tgt = wb_target(r2, k); end
    ok = ~isempty(k) && ~any(strcmp(w2, 'empty')) && ismember(tgt, u2) ...
        && strcmp(undecided_relabel(r2, tgt, 'empty'), 'solver_failed') ...
        && strcmp(undecided_relabel(r2, tgt, 'infeasible'), 'solver_failed') ...
        && strcmp(undecided_relabel(r2, tgt, 'ok'), 'ok');
    [npass, nfail] = check(ok, sprintf('(2) forced solver_fail: writebacks {%s}, undecided {%s}, target %s', ...
        strjoin(w2, ','), strjoin(u2, ','), tgt), npass, nfail);

    % (3)
    mmscore.adapt.testHook('force_writeback_status', 'infeasible');
    r3 = mmscore.prop.runScenario(fx, 'fixture_lp_tiny_contribution', ro);
    mmscore.adapt.testHook();
    w3 = wb_status(r3); u3 = getu(r3);
    k = find(strcmp(w3, 'empty'), 1); tgt3 = '';
    if ~isempty(k), tgt3 = wb_target(r3, k); end
    ok = ~isempty(k) && isempty(u3) && strcmp(undecided_relabel(r3, tgt3, 'empty'), 'empty');
    [npass, nfail] = check(ok, sprintf('(3) forced infeasible: writebacks {%s}, undecided {%s}', ...
        strjoin(w3, ','), strjoin(u3, ',')), npass, nfail);

    fprintf('--- test_od2b_solver_failed: %d passed, %d failed ---\n', npass, nfail);
end

function w = wb_status(res)
% the writeback status of every relation that wrote back
    w = {};
    for r = 1:numel(res.relations)
        if isfield(res.relations(r), 'writeback_status') && ~isempty(res.relations(r).writeback_status)
            w{end + 1} = res.relations(r).writeback_status; %#ok<AGROW>
        end
    end
end

function t = wb_target(res, k)
    n = 0; t = '';
    for r = 1:numel(res.relations)
        if isfield(res.relations(r), 'writeback_status') && ~isempty(res.relations(r).writeback_status)
            n = n + 1;
            if n == k, t = res.scenario.relations(r).target_symbol; return; end
        end
    end
end

function u = getu(res)
    u = {};
    if isfield(res, 'guarantee') && isfield(res.guarantee, 'undecided'), u = res.guarantee.undecided; end
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s\n', msg); end
end
