function [npass, nfail] = test_scoping_report()
%TEST_SCOPING_REPORT  Phase-3 acceptance: golden-output for print_scoping_report.
%
%   Golden-output test on one CLEAN and one CONFLICTED scenario. The captured
%   console output must match the expected text exactly.
%
%   Test-first: before the port, print_scoping_report is undefined so evalc
%   errors -> both checks FAIL (capability absent).
    npass = 0; nfail = 0;
    fprintf('==================== TEST: print_scoping_report golden ====================\n');

    json = fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', 'brake_caliper_clearance_mms.json');
    sid  = 'brake_mms_01_karacing_caliper_clearance';
    scen = load_mms_scenario(json, sid);

    % ---- CLEAN: permissive rule -> all-zero summary, no detail lines ----
    want_clean = sprintf(['\nPre-flight scoping consistency check:\n' ...
        '  relation conflicts: 0\n' ...
        '  conflict paths:     0\n' ...
        '  rule conflicts:     0\n' ...
        '  checker errors:     0\n']);
    try
        rep = check_scoping_consistency(scen, scoping_rule({}));
        got = evalc('print_scoping_report(rep)');
        okClean = strcmp(got, want_clean);
        if ~okClean, show_diff('clean', want_clean, got); end
        [npass,nfail] = tally(okClean, npass, nfail, 'clean scenario golden output');
    catch e
        fprintf('   clean capability absent: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, 'clean scenario golden output');
    end

    % ---- CONFLICTED: eps_source(1e9) > eps_target(1e6) along the d_disc ->
    %      g_bridge edge, thresholds large enough that no incoming edge is
    %      norm-blocked (0 relation conflicts) ----
    %
    %  ID-AGNOSTIC GOLDEN. The relation ID is deliberately NOT pinned: it is an
    %  authoring artefact, not behaviour. The committed corpus calls this edge
    %  CR3 and the rebuilt corpus calls it GB1 — same source, same target, same
    %  upr_type, same conflict — and a golden that pins the ID fails on a pure
    %  renumbering while saying nothing about the checker. What IS pinned: the
    %  four summary counts, the endpoints, the upr_type, both epsilons, and the
    %  full message text.
    conf = struct(); conf.d_disc = norm_threshold(1e9); conf.g_bridge = norm_threshold(1e6);
    want_conf = ['\nPre-flight scoping consistency check:\n' ...
        '  relation conflicts: 0\n' ...
        '  conflict paths:     0\n' ...
        '  rule conflicts:     1\n' ...
        '  checker errors:     0\n' ...
        '  Rule conflict \[(?<id>[^\]]+)\] d_disc -> g_bridge \(parametric\)\n' ...
        '    source allowed <= 1e\+09, target allowed <= 1e\+06\n' ...
        '    Rule conflict along d_disc -> g_bridge: source rule allows uncertainty norm <= 1e\+09, but target rule allows only <= 1e\+06\.\n'];
    try
        rep = check_scoping_consistency(scen, scoping_rule({}, Inf, conf));
        got = evalc('print_scoping_report(rep)');
        tok = regexp(got, ['^' want_conf '$'], 'names', 'once');
        okConf = ~isempty(tok);
        if okConf
            fprintf('   (relation ID seen: %s — not asserted, by design)\n', tok.id);
        else
            show_diff('conflicted', sprintf(strrep(want_conf, '\(', '(')), got);
        end
        [npass,nfail] = tally(okConf, npass, nfail, 'conflicted scenario golden output');
    catch e
        fprintf('   conflicted capability absent: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, 'conflicted scenario golden output');
    end

    fprintf('---- print_scoping_report: %d passed, %d failed ----\n', npass, nfail);
end

function show_diff(tag, want, got)
    fprintf('   [%s] GOLDEN MISMATCH\n   --- want ---\n%s\n   --- got ---\n%s\n', tag, want, got);
end
function [np,nf] = tally(ok, np, nf, name)
    if ok, np = np+1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf+1; fprintf('   [FAIL] %s\n', name); end
end
