function [npass, nfail] = test_attribution_diamond()
%TEST_ATTRIBUTION_DIAMOND  x1 contributes 12 to x4, not 24.
%
%   STEP-2 ROLE: FAILING TEST. Expected to FAIL on HEAD.
%
%   DEFECT UNDER TEST — a reconvergent source handed to the LP twice.
%   query_backward returns (sources, paths) as PARALLEL arrays, one entry per
%   path, so a root reached along two paths appears twice. query_backward_
%   weighted.m:124-129 then gives each of those entries its OWN disjoint
%   column group in the combined generator matrix. One physical xi is thereby
%   represented by two independent copies, free to take its extreme value in
%   each copy at once, and the same source is appended to `weights` twice.
%   compute_attribution_lp's objective masking (:109-111) is not the bug: it
%   faithfully computes a quantity whose inputs are already wrong.
%
%   THE INSTANCE. data/CPS-MMS-dataset/forest_diamond_mms.json:
%       x1 --[x2 = 2 x1]--> x2 --[x4 = 3 x2]--> x4      gain 6
%       x1 --[x3 = 3 x1]--> x3 --[x4 = 2 x3]--> x4      gain 6
%   x1 is declared with centre 10 and G = [2], i.e. x1 = 10 + 2*xi, half-width
%   2. Each path carries it to x4 with gain 6, so each per-path image of x1 on
%   row x4 has half-width 12.
%
%   GROUND TRUTH — 12, hand-computed, from SEMANTICS.md §2.
%       contrib(s, d) = 1/2 * width( intersection over paths p of [F_p Z_s]_d )
%   The two paths are two DETERMINATIONS of one quantity, not two inflows.
%   They agree (both gain 6), so the intersection is either one of them:
%       I_1 = I_2 = [-12, +12]  ->  contrib(x1, x4) = 12.
%   Agreeing per-path maps also put this case in SEMANTICS.md §3's EXACT
%   regime, so 12 is the exact coherent value and not a conservative bound.
%   SEAMS records the same thing independently: test_forest_diamond.m:19-24
%   reduces the diamond to x_i = K_i * x1 with K_4 = 6, one gain, not two.
%
%   Both summation variants give 24 and both are wrong (SEMANTICS.md §2):
%       incoherent  sum_p |F_p G_s|   = 12 + 12 = 24   <- what HEAD computes
%       coherent    |(sum_p F_p) G_s| = |6+6| * 2 = 24
%
%   SUBSTRATE-FREE BY DESIGN. The trace graph and the aggregated generator
%   matrix are built here from the values declared in forest_diamond_mms.json
%   rather than by running mmscore.prop.runScenario over the iFS core. The
%   defect is in how query_backward_weighted assembles column groups — pure
%   matrix bookkeeping upstream of any propagation — and the diamond's
%   constraint block is all-zero, so the run is unconstrained and the LP
%   branch is not even reached. Routing through the core would exercise the
%   identical assembly code while adding a CORA + Optimization-Toolbox
%   dependency. The corpus-routed counterpart is tests/test_forest_diamond.m.

    fprintf('\n=== attribution: diamond x1 -> x4 (SEMANTICS.md §2) ===\n');
    npass = 0; nfail = 0;

    % Declared in forest_diamond_mms.json; see header.
    R_X1        = 2;     % x1 half-width
    GAIN        = 6;     % composed gain along EITHER path
    EXPECT_CONTRIB = R_X1 * GAIN;   % = 12

    results = build_diamond();
    [sources, paths, weights] = query_backward_weighted(results, 'x4');

    fprintf('   query_backward_weighted returned %d entries for %d path(s)\n', ...
            numel(weights), numel(paths));
    for i = 1:numel(weights)
        fprintf('     %-3s  weight_raw = %-8.6g  via %s\n', ...
                weights(i).source, weights(i).weight_raw, ...
                strjoin(paths{i}, ' -> '));
    end

    % --- Precondition: the two paths agree, so the rule is EXACT here -----
    % (SEMANTICS.md §3 — exact when per-path maps coincide on row d.)
    is_x1 = strcmp(sources, 'x1');
    per_path = [weights(is_x1).weight_raw];
    [npass, nfail] = tally(numel(paths) == 2, npass, nfail, ...
        sprintf('both reconvergent paths present (expect 2, got %d)', ...
                numel(paths)));
    [npass, nfail] = tally( ...
        ~isempty(per_path) && all(abs(per_path - EXPECT_CONTRIB) < 1e-12), ...
        npass, nfail, ...
        sprintf(['per-path images of x1 on x4 all equal %g ' ...
                 '(agreeing maps => exact regime)'], EXPECT_CONTRIB));

    % --- The assertion under test -----------------------------------------
    % One physical source, therefore ONE attributed contribution.
    n_x1 = sum(is_x1);
    [npass, nfail] = tally(n_x1 == 1, npass, nfail, ...
        sprintf(['x1 is attributed exactly once, not once per path ' ...
                 '(expect 1 entry, got %d)'], n_x1));

    % Total attributed to x1 is the INTERSECTION of its per-path images,
    % not their sum. Summing over the entries is what any consumer of
    % `weights` does; it must come to 12.
    total_x1 = sum([weights(is_x1).weight_raw]);
    [npass, nfail] = tally(abs(total_x1 - EXPECT_CONTRIB) < 1e-12, ...
        npass, nfail, ...
        sprintf(['contrib(x1, x4) = %g (expect %g; both summation ' ...
                 'variants give %g)'], ...
                total_x1, EXPECT_CONTRIB, 2 * EXPECT_CONTRIB));

    fprintf('--- test_attribution_diamond: %d passed, %d failed ---\n', ...
            npass, nfail);
end


% ---------------------------------------------------------------------------
% the diamond, as declared in forest_diamond_mms.json
% ---------------------------------------------------------------------------

function r = build_diamond()
%BUILD_DIAMOND  Minimal results struct for query_backward_weighted.
%   Symbols, generator half-widths and relation gains are transcribed from
%   data/CPS-MMS-dataset/forest_diamond_mms.json. One independent generator
%   column per symbol, which is what model_aggregation produces for a set of
%   independently-declared native bands.
%
%   Constraint block: the JSON declares A = [0], b = 0 for every element, an
%   all-zero row. query_backward_weighted's has_constraints test
%   (any(A(:) ~= 0)) is therefore false and the run is unconstrained — so A
%   and b are passed as empty, exactly as the live path would treat them.
    symbols = {'x1', 'x2', 'x3', 'x4'};
    n = numel(symbols);

    % half-widths: x1 = 10 +/- 2, x2 = 20 +/- 20, x3 = 30 +/- 30, x4 = 60 +/- 40
    G = diag([2, 20, 30, 40]);

    % edge -> affine gain on the target row (from consistency_relations)
    edge_specs = { ...
        'x1', 'x2', 2; ...   % x2 = 2 * x1
        'x1', 'x3', 3; ...   % x3 = 3 * x1
        'x2', 'x4', 3; ...   % x4 = 3 * x2
        'x3', 'x4', 2};      % x4 = 2 * x3

    graph = trace_graph_init();
    for k = 1:size(edge_specs, 1)
        si = find(strcmp(symbols, edge_specs{k, 1}), 1);
        ti = find(strcmp(symbols, edge_specs{k, 2}), 1);
        F = eye(n);
        F(ti, si) = edge_specs{k, 3};
        ev = trace_event(edge_specs{k, 1}, edge_specs{k, 2}, 'affine', ...
                         F, zeros(n, 1), struct('c', zeros(n, 1), 'G', G), k);
        graph = trace_graph_add_event(graph, ev);
    end

    r.graph                = graph;
    r.scenario.symbols     = symbols;
    r.scenario.col_ranges  = {[1 1], [2 2], [3 3], [4 4]};
    r.trace_model(1).Z     = struct('G', G, 'A', [], 'b', []);
end


function [np, nf] = tally(ok, np, nf, name)
    if ok, np = np + 1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf + 1; fprintf('   [FAIL] %s\n', name);
    end
end
