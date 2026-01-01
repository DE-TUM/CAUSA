function [npass, nfail] = test_od2_malformed()
%TEST_OD2_MALFORMED  OD2 (eval_fix/od2/PREREG.md §1.3): a source_specific entry
%   must name a ROOT source. Fixture f1_identity_sum_then_rule.json: roots
%   d_disc, w_pad; intermediate g_bridge; c_max a fixed point.
%   (1) root_sources: {d_disc, w_pad} (c_max is a root of no physical relation
%       too: it is the target of a RULE edge only, so it is a root source).
%   (2) source_entry_kinds: d_disc -> root, g_bridge -> intermediate,
%       nosuch -> not_a_symbol.
%   (3) eval_source_specific_entries, invariant reading (per-source a_e):
%       {w_pad <= 1, g_bridge <= 1} is MALFORMED -> status 'malformed', tf
%       false; the entry table still lists w_pad with its a and result.
%   (4) a valid root that does not reach e: a = 0, evaluated (holds at eps 0).
%   (5) guard: runScenario with rules.c_max = source_specific('g_bridge', ...)
%       -> the edge into c_max is blocked with rule_status 'malformed'.

    npass = 0; nfail = 0;
    fprintf('============ TEST: OD2 malformed source_specific ============\n');
    fx = fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'f1_identity_sum_then_rule.json');
    sc = load_mms_scenario(fx, 'fixture_f1_identity_sum_then_rule');

    % (1)
    roots = root_sources(sc);
    ok1 = isempty(setxor(roots, {'d_disc', 'w_pad', 'c_max'}));
    [npass, nfail] = check(ok1, sprintf('(1) root_sources = {%s}', strjoin(sort(roots), ', ')), npass, nfail);

    % (2)
    p2 = source_specific('d_disc', norm_threshold(1), 'g_bridge', norm_threshold(1), 'nosuch', norm_threshold(1));
    K = source_entry_kinds(p2, sc);
    ok2 = isequal({K.kind}, {'root', 'intermediate', 'not_a_symbol'});
    [npass, nfail] = check(ok2, sprintf('(2) kinds = {%s}', strjoin({K.kind}, ', ')), npass, nfail);

    % (3) per-source contributions as delivered_extent would give them
    per = struct('source', {'w_pad', 'd_disc'}, 'contribution', {0.2, 0.5});
    p3 = source_specific('w_pad', norm_threshold(1), 'g_bridge', norm_threshold(1));
    [st3, tf3, T3] = eval_source_specific_entries(p3, per, sc);
    w = T3(strcmp({T3.source}, 'w_pad'));
    ok3 = strcmp(st3, 'malformed') && ~tf3 && ~isempty(w) && abs(w.a - 0.2) < 1e-15 && strcmp(w.result, 'holds');
    [npass, nfail] = check(ok3, sprintf('(3) malformed -> status %s, tf %d; w_pad listed: a=%g %s', ...
        st3, tf3, w.a, w.result), npass, nfail);

    % (4) d_disc is a root; per lists only w_pad -> a(d_disc) = 0, defined
    per4 = struct('source', {'w_pad'}, 'contribution', {0.2});
    p4 = source_specific('d_disc', norm_threshold(0));
    [st4, tf4, T4] = eval_source_specific_entries(p4, per4, sc);
    ok4 = strcmp(st4, 'ok') && tf4 && T4(1).a == 0 && strcmp(T4(1).result, 'holds');
    [npass, nfail] = check(ok4, sprintf('(4) root not reaching e -> a=0 evaluated: status %s, tf %d', st4, tf4), npass, nfail);

    % (5) guard
    S = scoping_rule({}, Inf, struct('c_max', source_specific('g_bridge', norm_threshold(100))));
    res = mmscore.prop.runScenario(fx, 'fixture_f1_identity_sum_then_rule', ...
        struct('verbose', false, 'stop_on_error', true, 'scoping_rule', S));
    ok5 = false; st5 = '';
    for j = 1:numel(res.graph.edges)
        e = res.graph.edges{j};
        if strcmp(e.target_id, 'c_max')
            st5 = ''; if isfield(e, 'rule_status'), st5 = e.rule_status; end
            ok5 = isfield(e, 'blocked') && e.blocked && strcmp(st5, 'malformed');
        end
    end
    [npass, nfail] = check(ok5, sprintf('(5) guard: edge into c_max blocked, rule_status %s', st5), npass, nfail);

    fprintf('--- test_od2_malformed: %d passed, %d failed ---\n', npass, nfail);
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s\n', msg); end
end
