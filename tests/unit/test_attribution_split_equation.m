function [npass, nfail] = test_attribution_split_equation()
%TEST_ATTRIBUTION_SPLIT_EQUATION  One equation encoded as several binary relations.
%
%   THE ENCODING. The corpus does not store an n-ary equation as one n-ary
%   relation. It stores one BINARY relation per upstream symbol, each with its
%   own relation id and all of them carrying the SAME expression. brake:
%
%       DD1  d_disc_cold -> d_disc   e1 = 1*e6 + 1*e9 + 2.02682e-09
%       DD2  d_growth    -> d_disc   e1 = 1*e6 + 1*e9 + 2.02682e-09
%       GB1  d_disc      -> g_bridge e5 = 1*e1 + 1*e4 + 7.20931e-10
%       GB2  w_pad       -> g_bridge e5 = 1*e1 + 1*e4 + 7.20931e-10
%
%   DD1 and DD2 are not two relations. They are two argument slots of one
%   equation, split across two edges purely as an encoding choice. Their
%   contributions must SUM.
%
%   WHY THIS BREAKS RELATION-ID KEYING. combine_at_merge classified merges by
%   RELATION ID. DD1 ~= DD2, so it read them as two independent determinations
%   of d_disc and INTERSECTED them. On brake that reports d_disc_cold as 1.2
%   where the truth is 2.8 — an UNDER-ESTIMATE, which SEMANTICS.md §3 forbids
%   outright ("never an under-estimate"). Intersecting things that must sum is
%   the one way the rule can lose contribution rather than overstate it.
%
%   The identity that matters is the EQUATION, not the relation id. Two edges
%   belong to one map iff they carry the same equation — same target, same
%   symbol-to-coefficient map, same offset.
%
%   GROUND TRUTH, hand-computed. Source s has half-width 1 throughout.
%
%     case A, merge at the target:
%         a = 2s, b = 3s, t = a + b   encoded as E1a (a->t) and E1b (b->t)
%         t = 5s  ->  contrib(s,t) = 5.      Relation-id keying gives 2.
%
%     case B, merge at an interior node with a shared suffix:
%         a = 2s, b = 3s, x = a + b   encoded as E2a (a->x) and E2b (b->x)
%         d = 4x
%         d = 4(2s+3s) = 20s  ->  contrib(s,d) = 20.  Relation-id keying gives 8.
%
%     case C, the guard in the other direction: two edges into one node that
%         carry DIFFERENT equations are still independent determinations and
%         must INTERSECT, not sum. Without this the fix would trade an
%         under-estimate for an over-estimate.
%             m = 2s  and  m = 5s, two separate equations, both into m
%             -> intersect: contrib(s, m) = 2, NOT 7.
%
%   SUBSTRATE-FREE: hand-built graph, unconstrained set, no iFS core, no LP.

    fprintf('\n=== split-equation encoding (one equation, several relation ids) ===\n');
    npass = 0; nfail = 0;

    [p, f] = case_split_at_target();    npass = npass + p; nfail = nfail + f;
    [p, f] = case_split_with_suffix();  npass = npass + p; nfail = nfail + f;
    [p, f] = case_distinct_equations(); npass = npass + p; nfail = nfail + f;

    fprintf('--- test_attribution_split_equation: %d passed, %d failed ---\n', ...
            npass, nfail);
end


function [npass, nfail] = case_split_at_target()
    fprintf('  A: t = a + b split into E1a / E1b, merge at target\n');
    edges = { ...
        's', 'a', 2, 'Ra',  'a = 2*s'; ...
        's', 'b', 3, 'Rb',  'b = 3*s'; ...
        'a', 't', 1, 'E1a', 't = 1*a + 1*b'; ...
        'b', 't', 1, 'E1b', 't = 1*a + 1*b'};
    [npass, nfail] = expect({'s','a','b','t'}, edges, 't', 5, ...
        'relation-id keying intersects and gives 2');
end


function [npass, nfail] = case_split_with_suffix()
    fprintf('  B: x = a + b split into E2a / E2b, then shared suffix x -> d\n');
    edges = { ...
        's', 'a', 2, 'Ra',  'a = 2*s'; ...
        's', 'b', 3, 'Rb',  'b = 3*s'; ...
        'a', 'x', 1, 'E2a', 'x = 1*a + 1*b'; ...
        'b', 'x', 1, 'E2b', 'x = 1*a + 1*b'; ...
        'x', 'd', 4, 'Rd',  'd = 4*x'};
    [npass, nfail] = expect({'s','a','b','x','d'}, edges, 'd', 20, ...
        'relation-id keying intersects and gives 8');
end


function [npass, nfail] = case_distinct_equations()
    fprintf('  C: two DIFFERENT equations into one node must still intersect\n');
    edges = { ...
        's', 'm', 2, 'Q1', 'm = 2*s'; ...
        's', 'm', 5, 'Q2', 'm = 5*s'};
    [npass, nfail] = expect({'s','m'}, edges, 'm', 2, ...
        'summing them would give 7 — an over-estimate');
end


function [npass, nfail] = expect(symbols, edges, target, want, note)
    npass = 0; nfail = 0;
    results = build(symbols, edges);
    [sources, paths, weights] = query_backward_weighted(results, target);

    for i = 1:numel(paths)
        fprintf('       path %d: %s\n', i, strjoin(paths{i}, ' -> '));
    end

    is_s = strcmp(sources, 's');
    [npass, nfail] = tally(sum(is_s) == 1, npass, nfail, ...
        sprintf('s attributed once (got %d)', sum(is_s)));

    got = sum([weights(is_s).weight_raw]);
    [npass, nfail] = tally(abs(got - want) < 1e-12, npass, nfail, ...
        sprintf('contrib(s, %s) = %g (expect %g; %s)', target, got, want, note));
end


function r = build(symbols, edge_specs)
%BUILD  Minimal results struct; s is column 1 with half-width 1.
    n = numel(symbols);
    G = eye(n);

    graph = trace_graph_init();
    for k = 1:size(edge_specs, 1)
        si = find(strcmp(symbols, edge_specs{k, 1}), 1);
        ti = find(strcmp(symbols, edge_specs{k, 2}), 1);
        F = eye(n);
        F(ti, si) = edge_specs{k, 3};
        ev = trace_event(edge_specs{k, 1}, edge_specs{k, 2}, 'parametric', ...
                         F, zeros(n, 1), struct('c', zeros(n, 1), 'G', G), k);
        ev.relation_id = edge_specs{k, 4};
        ev.expression  = edge_specs{k, 5};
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
