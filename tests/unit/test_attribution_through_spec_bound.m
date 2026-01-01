function [npass, nfail] = test_attribution_through_spec_bound()
%TEST_ATTRIBUTION_THROUGH_SPEC_BOUND  A certified part is a BOUND, not a transfer.
%
%   THE DEFECT. 27 of 28 certified parts on the rebuilt corpus, and 26 of 28
%   on the committed corpus, are reached ONLY through `constraint_based`
%   edges (`g_bridge <= c_max`). build_relation_dispatch.m:164 leaves those
%   edges at F = I, which is right for PROPAGATION — a bound is not a
%   transfer — but it is fatal for ATTRIBUTION, which composes the same F.
%
%   With the last hop at identity, F_compound's row at the certified-part
%   dimension is the identity row, so
%
%       gain = F_compound(d,:) * G_source
%
%   picks G_global(d, source_cols), which is identically zero for every
%   source other than the part itself. Attribution to a certified part is
%   therefore STRUCTURALLY ZERO, no matter how good the upstream physics is.
%   That is why src/eval/inject_physics_F.m has entries like
%   `'P_useful', 'P_min', 1.0  % pass-through to requirement`: it fabricates
%   the missing hop by hand, per domain, after the run.
%
%   WHAT IS ACTUALLY TRUE. A spec bound is a scale on the bounded quantity
%   (SEMANTICS.md §1 lists the pair for every part: c_max/g_bridge,
%   d_brake_max/d_safe, ...). How much uncertainty a source delivers to the
%   bound IS how much it delivers to the bounded quantity: the two move 1:1.
%   The attribution transform across a spec-bound edge is the pass-through,
%   coefficient 1 — which is exactly the number inject_physics_F was
%   hand-writing.
%
%   PROPAGATION IS NOT TOUCHED. The edge keeps F = I for propagation, so the
%   sets, the writeback and the committed corpus's numbers are unchanged.
%   Only attribution reads the pass-through, and only when the edge carries
%   no cross term of its own — so a run that has already been through
%   inject_physics_F (rq2_gate, run_attribution_exactness) finds a cross term
%   present and is left exactly as it was.
%
%   GROUND TRUTH, hand-computed. s has half-width 1.
%       q = 2*s            parametric, real transfer
%       q <= bound         constraint_based, F = I in propagation
%   The source delivers 2 to q, and the bound is q's scale, so
%       contrib(s, bound) = 2.
%   Before the fix this reads 0 — and reads 0 silently, with no warning and
%   no NaN, which is how it could be mistaken for a measurement.

    fprintf('\n=== attribution across a spec-bound (constraint) edge ===\n');
    npass = 0; nfail = 0;

    [p, f] = case_bound_passthrough();  npass = npass + p; nfail = nfail + f;
    [p, f] = case_injection_wins();     npass = npass + p; nfail = nfail + f;

    fprintf('--- test_attribution_through_spec_bound: %d passed, %d failed ---\n', ...
            npass, nfail);
end


function [npass, nfail] = case_bound_passthrough()
%CASE_BOUND_PASSTHROUGH  s -> q (gain 2) -> bound (constraint). Expect 2.
    npass = 0; nfail = 0;
    fprintf('  s -> q (gain 2) -> bound via constraint_based:\n');

    symbols = {'s', 'q', 'bound'};
    results = build(symbols, { ...
        's', 'q',     2, 'parametric',       'q = 2*s'; ...
        'q', 'bound', [], 'constraint_based', 'q <= bound'});

    [sources, ~, weights] = query_backward_weighted(results, 'bound');
    is_s = strcmp(sources, 's');
    got = sum([weights(is_s).weight_raw]);
    fprintf('     contrib(s, bound) = %g\n', got);

    [npass, nfail] = tally(sum(is_s) == 1, npass, nfail, ...
        sprintf('s is reported as a source of bound (got %d)', sum(is_s)));
    [npass, nfail] = tally(abs(got - 2) < 1e-12, npass, nfail, ...
        sprintf(['contrib(s, bound) = %g (expect 2; identity on the ' ...
                 'constraint edge gives 0)'], got));
end


function [npass, nfail] = case_injection_wins()
%CASE_INJECTION_WINS  An edge that already carries a cross term is untouched.
%   This is the guard that keeps inject_physics_F runs bit-identical: if a
%   caller has already written a transfer onto the spec-bound edge, the
%   pass-through must NOT be substituted on top of it.
    npass = 0; nfail = 0;
    fprintf('  spec-bound edge already carrying an injected cross term:\n');

    symbols = {'s', 'q', 'bound'};
    results = build(symbols, { ...
        's', 'q',     2,   'parametric',       'q = 2*s'; ...
        'q', 'bound', 0.5, 'constraint_based', 'q <= bound'});

    [sources, ~, weights] = query_backward_weighted(results, 'bound');
    is_s = strcmp(sources, 's');
    got = sum([weights(is_s).weight_raw]);
    fprintf('     contrib(s, bound) = %g\n', got);

    [npass, nfail] = tally(abs(got - 1) < 1e-12, npass, nfail, ...
        sprintf(['injected 0.5 is used as-is: %g (expect 1 = 2*0.5, ' ...
                 'not 2 — the pass-through must not override it)'], got));
end


function r = build(symbols, edge_specs)
%BUILD  Minimal results struct. An empty coefficient means the edge carries
%   F = I, exactly as build_relation_dispatch leaves a constraint_based edge.
    n = numel(symbols);
    G = eye(n);

    graph = trace_graph_init();
    for k = 1:size(edge_specs, 1)
        si = find(strcmp(symbols, edge_specs{k, 1}), 1);
        ti = find(strcmp(symbols, edge_specs{k, 2}), 1);
        F = eye(n);
        if ~isempty(edge_specs{k, 3})
            F(ti, si) = edge_specs{k, 3};
        end
        ev = trace_event(edge_specs{k, 1}, edge_specs{k, 2}, edge_specs{k, 4}, ...
                         F, zeros(n, 1), struct('c', zeros(n, 1), 'G', G), k);
        ev.relation_id = sprintf('R%d', k);
        ev.expression  = edge_specs{k, 5};
        % runScenario records the validated rule form on every rule edge;
        % a hand-built graph must declare it (A6 guard), unless a case tests
        % the guard itself (edge_specs column 6 = false).
        if strcmp(edge_specs{k, 4}, 'constraint_based') && ...
                (size(edge_specs, 2) < 6 || edge_specs{k, 6})
            ev.rule_form = 'unit';
        end
        graph = trace_graph_add_event(graph, ev);
    end

    cr = cell(1, n);
    for i = 1:n, cr{i} = [i i]; end

    r.graph               = graph;
    r.scenario.symbols    = symbols;
    r.scenario.col_ranges = cr;
    r.trace_model(1).Z    = struct('G', G, 'A', [], 'b', []);
end


function [np, nf] = tally(ok, np, nf, name)
    if ok, np = np + 1; fprintf('     [PASS] %s\n', name);
    else,  nf = nf + 1; fprintf('     [FAIL] %s\n', name);
    end
end
