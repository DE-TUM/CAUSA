function [npass, nfail] = test_attribution_fanin_positive_control()
%TEST_ATTRIBUTION_FANIN_POSITIVE_CONTROL  Additive fan-in must NOT be intersected.
%
%   STEP-2 ROLE: POSITIVE CONTROL. Expected to PASS on HEAD, and REQUIRED to
%   still pass after the reconvergence fix. It fails only if Step 3
%   over-corrects — if the fix intersects every source that has more than one
%   backward path, instead of only those whose paths each independently
%   DETERMINE the target.
%
%   WHY THIS HAS TO BE CONSTRUCTED BY HAND. SEMANTICS.md §6: additive fan-in
%   normally lives inside ONE relation's expression, and build_relation_
%   dispatch folds that whole expression into a single edge with a single F.
%   So in the corpus an additive fan-in is one edge from each of several
%   DIFFERENT sources — one path each — and never produces a duplicate
%   backward path for one source. All 27 multi-upstream relations across the
%   10 domains behave that way. The structure below therefore cannot be found
%   in the corpus and must be built deliberately; without it the Step-3 fix
%   could silently intersect things that ought to add, and no corpus test
%   would notice.
%
%   THE DISCRIMINATOR the fix must respect:
%
%     DIAMOND (intersect)        x4 = 6*x1 along path 1
%                                x4 = 6*x1 along path 2
%       Two SEPARATE relations each assert a complete value for x4. They are
%       two determinations of one quantity and must agree; combining them by
%       conjunction gives 12, not 24. See tests/test_attribution_diamond.m.
%
%     ADDITIVE FAN-IN (add)      t = a + b,  a = f(s),  b = g(s)
%       ONE relation defines t from several upstream quantities. Neither
%       incoming edge asserts a complete value for t — each carries a PART of
%       it. The parts add. Intersecting them would discard real contribution
%       and under-report the source, which SEMANTICS.md §3 forbids ("never an
%       under-estimate").
%
%   GROUND TRUTH is the composed map, hand-computed per case below. Nothing
%   here is read back out of the implementation.
%
%   SUBSTRATE-FREE BY DESIGN, as in tests/test_attribution_diamond.m: the
%   quantity under test is how column groups are assembled and combined, and
%   both cases are unconstrained, so no LP and no iFS core are involved.

    fprintf('\n=== positive control: additive fan-in must not be intersected ===\n');
    npass = 0; nfail = 0;

    % Case 1 — equal branches. s -> a, s -> b, t = a + b, so t = 2*s.
    %   per-path images : 1 and 1     intersection would give 1  (WRONG)
    %   composed truth  : t = 2*s     contribution = 2
    [p, f] = check_fanin('equal branches (t = 2s)', 1, 1, 2); ...
        npass = npass + p; nfail = nfail + f;

    % Case 2 — unequal branches. a = 2s, b = 3s, t = a + b, so t = 5*s.
    %   Sharper: the per-path images differ, so an intersection rule would
    %   collapse to the SMALLER one (2) rather than merely halving.
    %   composed truth  : t = 5*s     contribution = 5
    [p, f] = check_fanin('unequal branches (t = 5s)', 2, 3, 5); ...
        npass = npass + p; nfail = nfail + f;

    fprintf(['--- test_attribution_fanin_positive_control: %d passed, ' ...
             '%d failed ---\n'], npass, nfail);
end


function [npass, nfail] = check_fanin(label, gain_a, gain_b, expect)
%CHECK_FANIN  s reaches t along two ADDITIVE branches with the given gains.
%
%   s --[a = gain_a * s]--> a --\
%                                +--> t = a + b
%   s --[b = gain_b * s]--> b --/
%
%   s has half-width 1, so contrib(s, t) = |gain_a + gain_b| * 1 = EXPECT.
    npass = 0; nfail = 0;
    fprintf('  %s:\n', label);

    results = build_fanin(gain_a, gain_b);
    [sources, paths, weights] = query_backward_weighted(results, 't');

    for i = 1:numel(weights)
        fprintf('     %-3s  weight_raw = %-8.6g  via %s\n', ...
                weights(i).source, weights(i).weight_raw, ...
                strjoin(paths{i}, ' -> '));
    end

    % The structure really does give one source two backward paths — that is
    % the whole point of the control. If this stops holding, the control has
    % stopped controlling for anything and the numeric check below is void.
    is_s = strcmp(sources, 's');
    [npass, nfail] = tally(sum(is_s) >= 2 || numel(paths) == 2, npass, nfail, ...
        sprintf(['control is live: s reaches t along 2 backward paths ' ...
                 '(got %d paths)'], numel(paths)));

    total_s = sum([weights(is_s).weight_raw]);
    [npass, nfail] = tally(abs(total_s - expect) < 1e-12, npass, nfail, ...
        sprintf(['contrib(s, t) = %g (expect %g — additive parts ADD; ' ...
                 'intersecting would give %g)'], ...
                total_s, expect, min(gain_a, gain_b)));
end


function r = build_fanin(gain_a, gain_b)
%BUILD_FANIN  Minimal results struct for the additive fan-in above.
%
%   Edge a->t and edge b->t both carry F(t, ·) = 1 and both originate from
%   the SAME defining relation for t (t = a + b) — recorded on the edges as
%   induced_by.relation_id so a later fix can tell "parts of one relation"
%   from "separate relations each asserting a whole value". Nothing in the
%   current code reads it; it is written here because the discriminator is
%   what the control exists to protect.
    symbols = {'s', 'a', 'b', 't'};
    n = numel(symbols);
    G = diag([1, 1, 1, 1]);   % s has half-width 1; the rest are placeholders

    edge_specs = { ...
        's', 'a', gain_a, 'R_a'; ...
        's', 'b', gain_b, 'R_b'; ...
        'a', 't', 1,      'R_t'; ...    % both halves of ONE relation:
        'b', 't', 1,      'R_t'};       % t = a + b

    graph = trace_graph_init();
    for k = 1:size(edge_specs, 1)
        si = find(strcmp(symbols, edge_specs{k, 1}), 1);
        ti = find(strcmp(symbols, edge_specs{k, 2}), 1);
        F = eye(n);
        F(ti, si) = edge_specs{k, 3};
        induced_by = struct('kind', 'backward_induced_update', ...
                            'relation_id', edge_specs{k, 4});
        ev = trace_event(edge_specs{k, 1}, edge_specs{k, 2}, 'affine', ...
                         F, zeros(n, 1), struct('c', zeros(n, 1), 'G', G), ...
                         k, false, induced_by);
        graph = trace_graph_add_event(graph, ev);
    end

    r.graph               = graph;
    r.scenario.symbols    = symbols;
    r.scenario.col_ranges = {[1 1], [2 2], [3 3], [4 4]};
    r.trace_model(1).Z    = struct('G', G, 'A', [], 'b', []);
end


function [np, nf] = tally(ok, np, nf, name)
    if ok, np = np + 1; fprintf('     [PASS] %s\n', name);
    else,  nf = nf + 1; fprintf('     [FAIL] %s\n', name);
    end
end
