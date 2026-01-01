function [npass, nfail] = test_preflight_checker()
%TEST_PREFLIGHT_CHECKER  Phase-2 acceptance: pre-flight scoping checker.
%
%   (a) a rule-to-rule conflict (eps_source > eps_target along a relation) is
%       flagged (summary.num_rule_conflicts >= 1);
%   (b) a consistent rule set passes clean (num_rule_conflicts == 0);
%   (c) warn-vs-abort toggle: runScenario with abort_on_rule_conflict=true on a
%       conflicted rule set ERRORS; with the toggle false it does NOT error;
%   (d) the checker is prediction-only: running it mutates no input state.
%
%   Test-first: before the port, (a)/(b)/(d) FAIL because check_scoping_consistency
%   is absent; (c) FAILs because runScenario has no abort toggle yet (so it never
%   errors, and the "abort" assertion fails).
    npass = 0; nfail = 0;
    fprintf('==================== TEST: pre-flight scoping checker ====================\n');

    json = fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', 'brake_caliper_clearance_mms.json');
    sid  = 'brake_mms_01_karacing_caliper_clearance';
    scen = load_mms_scenario(json, sid);

    % conflicted rules: along CR3 (d_disc -> g_bridge), source allows a LOOSER
    % norm (0.5) than the target (0.05) -> eps_source > eps_target -> conflict.
    conf = struct(); conf.d_disc = norm_threshold(0.5); conf.g_bridge = norm_threshold(0.05);
    S_conflict = scoping_rule({}, Inf, conf);
    % consistent rules: source TIGHTER than target -> no conflict.
    okr = struct(); okr.d_disc = norm_threshold(0.01); okr.g_bridge = norm_threshold(0.5);
    S_ok = scoping_rule({}, Inf, okr);

    % ---- (a) conflict is flagged ----
    try
        rep = check_scoping_consistency(scen, S_conflict);
        okA = isfield(rep, 'summary') && rep.summary.num_rule_conflicts >= 1;
        [npass,nfail] = tally(okA, npass, nfail, '(a) rule conflict eps_source>eps_target is flagged');
    catch e
        fprintf('   (a) capability absent: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, '(a) rule conflict eps_source>eps_target is flagged');
    end

    % ---- (b) consistent rule set is clean ----
    try
        rep = check_scoping_consistency(scen, S_ok);
        okB = isfield(rep, 'summary') && rep.summary.num_rule_conflicts == 0;
        [npass,nfail] = tally(okB, npass, nfail, '(b) consistent rule set passes clean (0 rule conflicts)');
    catch e
        fprintf('   (b) capability absent: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, '(b) consistent rule set passes clean (0 rule conflicts)');
    end

    % ---- (d) prediction-only: no input-state mutation ----
    try
        scen_before = scen;
        rep = check_scoping_consistency(scen, S_conflict); %#ok<NASGU>
        okD = isequaln(scen, scen_before);
        [npass,nfail] = tally(okD, npass, nfail, '(d) checker is prediction-only (input scenario unchanged)');
    catch e
        fprintf('   (d) capability absent: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, '(d) checker is prediction-only (input scenario unchanged)');
    end

    % ---- (c) warn-vs-abort toggle via runScenario ----
    baseopts = struct('verbose',false,'stop_on_error',false,'scoping_rule',S_conflict, ...
        'forward_symbol','d_disc','query_symbol','c_max','preflight_scoping_check',true);
    % abort ON -> must error
    aborted = false;
    try
        o = baseopts; o.abort_on_rule_conflict = true;
        mmscore.prop.runScenario(json, sid, o);
    catch
        aborted = true;
    end
    % abort OFF -> must NOT error
    warned_ok = true;
    try
        o = baseopts; o.abort_on_rule_conflict = false;
        mmscore.prop.runScenario(json, sid, o);
    catch
        warned_ok = false;
    end
    okC = aborted && warned_ok;
    [npass,nfail] = tally(okC, npass, nfail, '(c) abort-on-rule-conflict toggle: aborts when true, proceeds when false');

    fprintf('---- pre-flight checker: %d passed, %d failed ----\n', npass, nfail);
end

function [np,nf] = tally(ok, np, nf, name)
    if ok, np = np+1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf+1; fprintf('   [FAIL] %s\n', name); end
end
