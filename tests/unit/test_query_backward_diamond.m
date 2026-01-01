function [npass, nfail] = test_query_backward_diamond()
%TEST_QUERY_BACKWARD_DIAMOND  Port of SEAMS tests/test_query_backward_diamond.m.
%
%   STEP-2 ROLE: REGRESSION GUARD (expected to PASS on HEAD and after the fix).
%   This is the shared-ancestor case SEAMS already got right, and the
%   reconvergence fix must not disturb it. It is listed here because the
%   committed-corpus behaviour has to stay bit-identical through Step 3.
%
%   Two structures, both substrate-free (no iFS core, no CORA, no LP):
%
%   (A) SEAMS shared-ancestor diamond, ported verbatim in substance:
%         Z_spec --------------------> stress
%         Z_mat  --> temperature ----> stress
%       Two independent roots reach one target. A node-tracking traversal
%       would mark 'stress' visited on the first path and lose the second;
%       the edge-tracking traversal in query_backward.m finds both.
%
%   (B) The MMSCORE diamond of data/CPS-MMS-dataset/forest_diamond_mms.json,
%       as a pure trace graph:
%         x1 --> x2 --> x4     (gains 2 then 3)
%         x1 --> x3 --> x4     (gains 3 then 2)
%       ONE root reaches the target along TWO paths. Both paths must be
%       returned. What that reconvergence means NUMERICALLY is asserted in
%       tests/test_attribution_diamond.m, not here: this file only fixes the
%       structural contract of query_backward.
%
%   GROUND TRUTH: SEAMS tests/test_query_backward_diamond.m (behaviour of
%   record) and the relation list in forest_diamond_mms.json. No expected
%   value is taken from what MMSCORE currently produces.

    fprintf('\n=== query_backward: diamond / shared-ancestor structure ===\n');
    npass = 0; nfail = 0;

    [p, f] = case_seams_shared_ancestor();  npass = npass + p; nfail = nfail + f;
    [p, f] = case_mmscore_reconvergent();    npass = npass + p; nfail = nfail + f;

    fprintf('--- test_query_backward_diamond: %d passed, %d failed ---\n', npass, nfail);
end


function [npass, nfail] = case_seams_shared_ancestor()
%CASE_SEAMS_SHARED_ANCESTOR  SEAMS diamond: two roots, one shared target.
    npass = 0; nfail = 0;

    graph = build_graph({ ...
        'Z_spec',      'stress'; ...
        'Z_mat',       'temperature'; ...
        'temperature', 'stress'});

    % Forward reachability (SEAMS asserts these alongside the backward query).
    targets_mat  = query_forward(graph, 'Z_mat');
    [npass, nfail] = tally(ismember('temperature', targets_mat) && ...
        ismember('stress', targets_mat), npass, nfail, ...
        'fwd(Z_mat) reaches temperature and stress');

    targets_spec = query_forward(graph, 'Z_spec');
    [npass, nfail] = tally(ismember('stress', targets_spec) && ...
        ~ismember('temperature', targets_spec), npass, nfail, ...
        'fwd(Z_spec) reaches stress only');

    % Backward query must find BOTH independent roots.
    [sources, paths] = query_backward(graph, 'stress');

    [npass, nfail] = tally(ismember('Z_spec', sources) && ...
        ismember('Z_mat', sources), npass, nfail, ...
        'bwd(stress) finds both roots Z_spec and Z_mat');

    [npass, nfail] = tally(numel(unique(sources)) == 2, npass, nfail, ...
        sprintf('bwd(stress) distinct roots == 2 (got %d)', ...
                numel(unique(sources))));

    [npass, nfail] = tally( ...
        has_path(paths, {'Z_spec', 'stress'}), npass, nfail, ...
        'path Z_spec -> stress present');
    [npass, nfail] = tally( ...
        has_path(paths, {'Z_mat', 'temperature', 'stress'}), npass, nfail, ...
        'path Z_mat -> temperature -> stress present');
end


function [npass, nfail] = case_mmscore_reconvergent()
%CASE_MMSCORE_RECONVERGENT  forest_diamond_mms.json as a trace graph.
%   One root, two paths. Both must survive the traversal.
    npass = 0; nfail = 0;

    graph = build_graph({ ...
        'x1', 'x2'; ...
        'x1', 'x3'; ...
        'x2', 'x4'; ...
        'x3', 'x4'});

    [sources, paths] = query_backward(graph, 'x4');

    [npass, nfail] = tally(numel(paths) == 2, npass, nfail, ...
        sprintf('bwd(x4) returns both reconvergent paths (expect 2, got %d)', ...
                numel(paths)));

    [npass, nfail] = tally( ...
        has_path(paths, {'x1', 'x2', 'x4'}), npass, nfail, ...
        'path x1 -> x2 -> x4 present');
    [npass, nfail] = tally( ...
        has_path(paths, {'x1', 'x3', 'x4'}), npass, nfail, ...
        'path x1 -> x3 -> x4 present');

    % x1 is the ONLY root of x4. Whether the implementation reports it once
    % or once per path is an API question settled in Step 3; the invariant
    % that holds either way is that no OTHER node is ever reported as a root.
    [npass, nfail] = tally(isequal(unique(sources), {'x1'}), npass, nfail, ...
        'x1 is the only root of x4');
end


% ---------------------------------------------------------------------------
% helpers
% ---------------------------------------------------------------------------

function graph = build_graph(edge_list)
%BUILD_GRAPH  Trace graph from an Nx2 cell of {source, target} pairs.
%   Transforms are identity: this file asserts STRUCTURE only, so the
%   numeric payload is irrelevant and deliberately inert.
    graph = trace_graph_init();
    z_ref = struct('c', 0, 'G', 1);
    for k = 1:size(edge_list, 1)
        ev = trace_event(edge_list{k, 1}, edge_list{k, 2}, 'parametric', ...
                         1, 0, z_ref, k);
        graph = trace_graph_add_event(graph, ev);
    end
end


function tf = has_path(paths, want)
%HAS_PATH  True iff WANT appears among PATHS (forward order, exact match).
    tf = false;
    for i = 1:numel(paths)
        if isequal(paths{i}(:)', want(:)')
            tf = true;
            return;
        end
    end
end


function [np, nf] = tally(ok, np, nf, name)
    if ok, np = np + 1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf + 1; fprintf('   [FAIL] %s\n', name);
    end
end
