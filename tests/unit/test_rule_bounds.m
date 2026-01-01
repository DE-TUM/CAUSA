function [npass, nfail] = test_rule_bounds()
%TEST_RULE_BOUNDS  A1-A3 and the A5/A6 guard (eval_fix/A1A3_FIX.md).
%
%   Hand-derived values:
%     (1) A1: brake_caliper c_max loads with centre 54 (its fixed_value), not 0.
%     (2) A2: a '<=' rule edge is checked against its own bound: d_max = 7 =
%         the bound element's centre, not the centre of global symbol #1 (= 2).
%     (3) A2: a note "threshold=7" agreeing with the bound is accepted;
%         "threshold=4" raises ruleBoundConflict; a bound with width raises
%         ruleBoundNotPoint.
%     (4) A3: source x in [0,10] (c 5, G 5) against bound 7:
%         '<=' keeps x in [0, 7 - 1e-9], '>=' keeps x in [7 + 1e-9, 10].
%     (5) guard: 'r <= B' is 'unit'; 'a + 2*b <= B' where r is defined in id
%         space as 'e3 = 1*e1 + 2*e2 + 0' is 'definition'; 'a*b <= B' raises
%         unsupportedForm; an operator mismatch raises unsupportedForm.
%     (6) guard: a spec-bound pass-through on an edge without a validated
%         rule form raises unvalidatedPassthrough.

    npass = 0; nfail = 0;
    fprintf('============ TEST: rule bounds, direction, rule-form guard ============\n');

    % (1) A1 on real data
    doms = mmscore.io.corpus(); d = doms(strcmp({doms.name}, 'brake_caliper'));
    sc = load_mms_scenario(fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', d.json_file), d.scenario_id);
    k = find(strcmp(sc.symbols, 'c_max'));
    cc = sc.uncertainties(k).Z.c(k);
    [npass, nfail] = check(cc == 54, sprintf('(1) c_max centre = %g (declared fixed_value 54)', cc), npass, nfail);

    % symbols: x (source), y (unused, global row 1 is 'g1' with centre 2), B (bound)
    syms = {'g1', 'x', 'B'};
    Z = conZonotope([2; 5; 7], [0 0; 5 0; 0 0]);   % the dispatch reads Z.A, Z.b
    W = [0; 5; 0];
    rule = struct('id', 'R', 'upr_type', 'constraint_based', 'operator', '<=', ...
                  'source_symbol', 'x', 'target_symbol', 'B', 'expression', 'x <= B', ...
                  'consistency_check_result', struct('note', 'requirement check'));

    % (2)
    [~, ~, ~, nt] = build_relation_dispatch(rule, Z, Z, syms, W);
    [npass, nfail] = check(nt.d_max == 7 && strcmp(nt.direction, 'le'), ...
        sprintf('(2) d_max = %g (bound 7; global symbol #1 centre would be 2), direction %s', nt.d_max, nt.direction), npass, nfail);

    % (3)
    r3 = rule; r3.consistency_check_result = struct('note', 'bound. threshold=7, upper margin=1');
    [~, ~, ~, n3] = build_relation_dispatch(r3, Z, Z, syms, W);
    [npass, nfail] = check(n3.d_max == 7, '(3a) agreeing note threshold accepted', npass, nfail);
    r3.consistency_check_result = struct('note', 'bound. threshold=4');
    id = err_id(@() build_relation_dispatch(r3, Z, Z, syms, W));
    [npass, nfail] = check(strcmp(id, 'mmscore:dispatch:ruleBoundConflict'), sprintf('(3b) conflicting threshold -> %s', id), npass, nfail);
    id = err_id(@() build_relation_dispatch(rule, Z, Z, syms, [0; 5; 1]));
    [npass, nfail] = check(strcmp(id, 'mmscore:dispatch:ruleBoundNotPoint'), sprintf('(3c) bound with width -> %s', id), npass, nfail);

    % (4) A3: split intervals on the source coordinate
    Zs = struct('c', [5; 7], 'G', [5; 0]);
    zs = conZonotope(Zs.c, Zs.G); zt = zs;
    Yle = constraint_based_cs_adapted(zs, zt, 7, eye(2), 'le'); Ile = interval(Yle);
    Yge = constraint_based_cs_adapted(zs, zt, 7, eye(2), 'ge'); Ige = interval(Yge);
    lo_le = infimum(Ile); hi_le = supremum(Ile); lo_ge = infimum(Ige); hi_ge = supremum(Ige);
    ok4 = abs(lo_le(1) - 0) < 1e-9 && abs(hi_le(1) - (7 - 1e-9)) < 1e-9 && ...
          abs(lo_ge(1) - (7 + 1e-9)) < 1e-9 && abs(hi_ge(1) - 10) < 1e-9;
    [npass, nfail] = check(ok4, sprintf('(4) <= keeps [%.10g, %.10g]; >= keeps [%.10g, %.10g]', ...
        lo_le(1), hi_le(1), lo_ge(1), hi_ge(1)), npass, nfail);

    % (5) rule-form guard on a hand-built scenario
    s5 = struct();
    s5.symbols = {'a', 'b', 'r', 'B'};
    s5.meta = struct('scenario_id', 'fixture');
    s5.uncertainties = struct('symbol', s5.symbols, 'global_row', {1, 2, 3, 4}, ...
        'element_id', {'e1', 'e2', 'e3', 'e4'}, ...
        'Z', repmat({struct('c', [1; 2; 5; 9], 'G', diag([0.5 0.25 0 0]))}, 1, 4));
    def = struct('id', 'D1', 'operator', 'affine', 'expression', 'e3 = 1*e1 + 2*e2 + 0', ...
                 'source_symbol', 'a', 'target_symbol', 'r');
    mk = @(id, ex, op) struct('id', id, 'operator', op, 'expression', ex, ...
                              'source_symbol', 'r', 'target_symbol', 'B');
    s5.relations = [def, mk('U', 'r <= B', '<=')];
    f = validate_rule_forms(s5);
    [npass, nfail] = check(numel(f) == 1 && strcmp(f.form, 'unit'), '(5a) r <= B is unit', npass, nfail);
    s5.relations = [def, mk('D', 'a + 2*b <= B', '<=')];
    f = validate_rule_forms(s5);
    [npass, nfail] = check(numel(f) == 1 && strcmp(f.form, 'definition'), ...
        sprintf('(5b) a + 2*b <= B matches r''s definition: %s', f.form), npass, nfail);
    s5.relations = [def, mk('X', 'a*b <= B', '<=')];
    id = err_id(@() validate_rule_forms(s5));
    [npass, nfail] = check(strcmp(id, 'mmscore:rules:unsupportedForm'), sprintf('(5c) a*b <= B -> %s', id), npass, nfail);
    s5.relations = [def, mk('O', 'r >= B', '<=')];
    id = err_id(@() validate_rule_forms(s5));
    [npass, nfail] = check(strcmp(id, 'mmscore:rules:unsupportedForm'), sprintf('(5d) operator mismatch -> %s', id), npass, nfail);

    % (6) unvalidated pass-through
    id = err_id(@() query_backward_weighted(tiny_graph(false), 'B'));
    [npass, nfail] = check(strcmp(id, 'mmscore:rules:unvalidatedPassthrough'), ...
        sprintf('(6a) unvalidated pass-through -> %s', id), npass, nfail);
    [srcs, ~, w] = query_backward_weighted(tiny_graph(true), 'B');
    got = sum([w(strcmp(srcs, 's')).weight_raw]);
    [npass, nfail] = check(abs(got - 2) < 1e-12, sprintf('(6b) validated pass-through: contrib(s, B) = %g (expect 2)', got), npass, nfail);

    fprintf('  rule-bound fixture: %d passed, %d failed\n', npass, nfail);
end

function r = tiny_graph(validated)
    symbols = {'s', 'q', 'B'}; n = 3; G = eye(n);
    graph = trace_graph_init();
    spec = {'s', 'q', 2, 'parametric', 'q = 2*s'; 'q', 'B', [], 'constraint_based', 'q <= B'};
    for k = 1:2
        si = find(strcmp(symbols, spec{k,1})); ti = find(strcmp(symbols, spec{k,2}));
        F = eye(n); if ~isempty(spec{k,3}), F(ti, si) = spec{k,3}; end
        ev = trace_event(spec{k,1}, spec{k,2}, spec{k,4}, F, zeros(n,1), struct('c', zeros(n,1), 'G', G), k);
        ev.relation_id = sprintf('R%d', k); ev.expression = spec{k,5};
        if validated && k == 2, ev.rule_form = 'unit'; end
        graph = trace_graph_add_event(graph, ev);
    end
    cr = cell(1, n); for i = 1:n, cr{i} = [i i]; end
    r.graph = graph; r.scenario.symbols = symbols; r.scenario.col_ranges = cr;
    r.trace_model(1).Z = struct('G', G, 'A', [], 'b', []);
end

function id = err_id(fn)
    id = '';
    try, fn(); catch ME, id = ME.identifier; end
end

function [np, nf] = check(ok, msg, np, nf)
    if ok, fprintf('  [PASS] %s\n', msg); np = np + 1;
    else,  fprintf('  [FAIL] %s\n', msg); nf = nf + 1; end
end
