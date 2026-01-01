function [npass, nfail] = test_attribution_interior_fanin()
%TEST_ATTRIBUTION_INTERIOR_FANIN  Additive fan-in at an INTERIOR node.
%
%   The positive control in tests/test_attribution_fanin_positive_control.m
%   merges its two branches AT THE TARGET, so the relation that adds them is
%   the last edge of both paths. This file moves the merge upstream and puts a
%   SHARED SUFFIX after it:
%
%       s --[R_a: a = 2 s]--> a --\
%                                  >--[R_x: x = a + b]--> x --[R_d: d = 4 x]--> d
%       s --[R_b: b = 3 s]--> b --/
%
%   Both backward paths now end with the SAME final edge (x -> d, relation
%   R_d, predecessor x). A classifier that looks only at the final edge
%   therefore cannot see the merge at all: it sees one relation and one
%   predecessor, concludes the two paths are the same determination diverging
%   somewhere upstream, and intersects them. The merge it needs to classify
%   happened at x, one hop earlier.
%
%   GROUND TRUTH, hand-computed. Every relation is exact and affine:
%       x = a + b = 2 s + 3 s = 5 s
%       d = 4 x   = 20 s
%   s is declared with half-width 1, so
%       contrib(s, d) = |20| * 1 = 20.
%   The two edges entering x carry the SAME relation R_x from DIFFERENT
%   predecessors (a and b) — they are argument slots of one n-ary expression,
%   so they combine by coherent SUM (SEMANTICS.md §6). The shared suffix
%   R_d is a common linear factor and scales the sum; it does not turn the
%   sum into a conjunction.
%
%   WHAT THE WRONG ANSWERS LOOK LIKE:
%       intersection of the per-path images  ->  min(2*4, 3*4) = 8
%       per-path summation as before the fix ->  8 + 12        = 24
%   Only combination at the MERGE NODE gives 20.
%
%   Nested merges must work the same way, so the second case below chains two
%   interior fan-ins and checks the rule is applied recursively rather than
%   once at the shallowest merge.
%
%   SUBSTRATE-FREE, like the other attribution tests: the graph and generator
%   matrix are hand-built, the set is unconstrained, and no iFS core, CORA or
%   LP is involved.

    fprintf('\n=== interior additive fan-in with a shared suffix ===\n');
    npass = 0; nfail = 0;

    [p, f] = case_single_merge();  npass = npass + p; nfail = nfail + f;
    [p, f] = case_nested_merge();  npass = npass + p; nfail = nfail + f;

    fprintf('--- test_attribution_interior_fanin: %d passed, %d failed ---\n', ...
            npass, nfail);
end


function [npass, nfail] = case_single_merge()
%CASE_SINGLE_MERGE  One interior merge, one shared suffix edge. Expect 20.
    npass = 0; nfail = 0;
    fprintf('  merge at x, suffix x -> d:\n');

    symbols = {'s', 'a', 'b', 'x', 'd'};
    edges = { ...
        's', 'a', 2, 'R_a'; ...
        's', 'b', 3, 'R_b'; ...
        'a', 'x', 1, 'R_x'; ...    % x = a + b : one relation,
        'b', 'x', 1, 'R_x'; ...    %             two argument slots
        'x', 'd', 4, 'R_d'};

    results = build(symbols, edges);
    [sources, paths, weights] = query_backward_weighted(results, 'd');
    report(sources, paths, weights);

    [npass, nfail] = tally(numel(paths) == 2, npass, nfail, ...
        sprintf('two backward paths from s to d (got %d)', numel(paths)));

    is_s  = strcmp(sources, 's');
    [npass, nfail] = tally(sum(is_s) == 1, npass, nfail, ...
        sprintf('s attributed once (got %d entries)', sum(is_s)));

    got = sum([weights(is_s).weight_raw]);
    [npass, nfail] = tally(abs(got - 20) < 1e-12, npass, nfail, ...
        sprintf(['contrib(s, d) = %g (expect 20 = 4*(2+3); intersecting ' ...
                 'gives 8, per-path summation gives 24)'], got));
end


function [npass, nfail] = case_nested_merge()
%CASE_NESTED_MERGE  Two interior merges in series, so the rule must recurse.
%
%       s --[R_p: p = 2 s]--> p --\
%                                  >--[R_u: u = p + q]--> u --\
%       s --[R_q: q = 3 s]--> q --/                            \
%                                                               >--[R_w: w = u + v]--> w --[R_z: z = 5 w]--> z
%       s --[R_v: v = 4 s]--> v ------------------------------/
%
%   u = p + q = 5 s ;  w = u + v = 9 s ;  z = 5 w = 45 s.
%   Three paths, all ending with the same suffix w -> z. The inner merge at u
%   must be resolved before the outer merge at w; classifying once at the
%   shallowest merge would fold p and q together incorrectly.
    npass = 0; nfail = 0;
    fprintf('  nested merges at u then w, suffix w -> z:\n');

    symbols = {'s', 'p', 'q', 'v', 'u', 'w', 'z'};
    edges = { ...
        's', 'p', 2, 'R_p'; ...
        's', 'q', 3, 'R_q'; ...
        's', 'v', 4, 'R_v'; ...
        'p', 'u', 1, 'R_u'; ...    % u = p + q
        'q', 'u', 1, 'R_u'; ...
        'u', 'w', 1, 'R_w'; ...    % w = u + v
        'v', 'w', 1, 'R_w'; ...
        'w', 'z', 5, 'R_z'};

    results = build(symbols, edges);
    [sources, paths, weights] = query_backward_weighted(results, 'z');
    report(sources, paths, weights);

    [npass, nfail] = tally(numel(paths) == 3, npass, nfail, ...
        sprintf('three backward paths from s to z (got %d)', numel(paths)));

    is_s = strcmp(sources, 's');
    [npass, nfail] = tally(sum(is_s) == 1, npass, nfail, ...
        sprintf('s attributed once (got %d entries)', sum(is_s)));

    got = sum([weights(is_s).weight_raw]);
    [npass, nfail] = tally(abs(got - 45) < 1e-12, npass, nfail, ...
        sprintf('contrib(s, z) = %g (expect 45 = 5*((2+3)+4))', got));
end


% ---------------------------------------------------------------------------
% helpers
% ---------------------------------------------------------------------------

function r = build(symbols, edge_specs)
%BUILD  Minimal results struct. Source s has half-width 1; the other symbols
%   carry placeholder generators of their own, as a real aggregated trace
%   model would. Unconstrained, so no LP is involved.
    n = numel(symbols);
    G = eye(n);

    graph = trace_graph_init();
    for k = 1:size(edge_specs, 1)
        si = find(strcmp(symbols, edge_specs{k, 1}), 1);
        ti = find(strcmp(symbols, edge_specs{k, 2}), 1);
        F = eye(n);
        F(ti, si) = edge_specs{k, 3};
        ev = trace_event(edge_specs{k, 1}, edge_specs{k, 2}, 'affine', ...
                         F, zeros(n, 1), struct('c', zeros(n, 1), 'G', G), k);
        ev.relation_id = edge_specs{k, 4};
        graph = trace_graph_add_event(graph, ev);
    end

    cr = cell(1, n);
    for i = 1:n, cr{i} = [i i]; end

    r.graph               = graph;
    r.scenario.symbols    = symbols;
    r.scenario.col_ranges = cr;
    r.trace_model(1).Z    = struct('G', G, 'A', [], 'b', []);
end


function report(sources, paths, weights)
    for i = 1:numel(paths)
        fprintf('     path %d: %s\n', i, strjoin(paths{i}, ' -> '));
    end
    for i = 1:numel(weights)
        fprintf('     %-3s  weight_raw = %-8.6g  (%d path(s), agree=%d)\n', ...
                weights(i).source, weights(i).weight_raw, ...
                weights(i).n_paths, weights(i).paths_agree);
    end
    if false, disp(sources); end
end


function [np, nf] = tally(ok, np, nf, name)
    if ok, np = np + 1; fprintf('     [PASS] %s\n', name);
    else,  nf = nf + 1; fprintf('     [FAIL] %s\n', name);
    end
end
