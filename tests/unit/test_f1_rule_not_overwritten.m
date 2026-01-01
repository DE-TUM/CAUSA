function [npass, nfail] = test_f1_rule_not_overwritten()
%TEST_F1_RULE_NOT_OVERWRITTEN  OD2 F1 (eval_fix/od2/PREREG.md §1.1).
%   runScenario used to overwrite the scoping rule S with a relation's
%   identity_sum ({syms, coeffs}), so every gate check AFTER the first
%   identity_coupled relation saw no rule and returned allowed = true.
%   Fixture data/fixtures/f1_identity_sum_then_rule.json: CR4 (identity,
%   g_bridge = d_disc + w_pad, carries an identity_sum) precedes the rule edge
%   CR5 (g_bridge <= c_max). Run with scoping_rule({'c_max'}): the edge into
%   c_max must be BLOCKED. Pre-registered: FAILS before the rename, PASSES after.

    npass = 0; nfail = 0;
    fprintf('============ TEST: F1 scoping rule not overwritten ============\n');
    fx = fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'f1_identity_sum_then_rule.json');
    res = mmscore.prop.runScenario(fx, 'fixture_f1_identity_sum_then_rule', ...
        struct('verbose', false, 'stop_on_error', true, 'scoping_rule', scoping_rule({'c_max'})));

    % precondition: CR4 really is identity_coupled with an identity_sum
    k = find(strcmp({res.relations.id}, 'CR4'), 1);
    n = res.relations(k).notes;
    pre = isstruct(n) && isfield(n, 'mode') && strcmp(n.mode, 'identity_coupled') ...
          && isfield(n, 'identity_sum') && ~isempty(n.identity_sum);
    [npass, nfail] = check(pre, '(0) precondition: CR4 is identity_coupled with an identity_sum', npass, nfail);

    blocked = [];
    for j = 1:numel(res.graph.edges)
        e = res.graph.edges{j};
        if strcmp(e.target_id, 'c_max')
            blocked(end + 1) = isfield(e, 'blocked') && e.blocked; %#ok<AGROW>
        end
    end
    [npass, nfail] = check(~isempty(blocked) && all(blocked), ...
        sprintf('(1) the rule edge into c_max is blocked (%d edge(s), blocked = %s)', ...
                numel(blocked), mat2str(blocked)), npass, nfail);
    fprintf('--- test_f1_rule_not_overwritten: %d passed, %d failed ---\n', npass, nfail);
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s\n', msg); end
end
