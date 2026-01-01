function [npass, nfail] = test_path_completeness_railway()
%TEST_PATH_COMPLETENESS_RAILWAY  query_backward must return EVERY structural path.
%
%   STEP-2 ROLE: FAILING TEST. Expected to FAIL on HEAD.
%
%   DEFECT UNDER TEST — global visited-edge set.
%   query_backward.m:15 allocates ONE visited_edges set for the whole
%   traversal and :32-37 refuses any edge already in it. A shared downstream
%   edge is therefore consumable exactly once: the first path through it wins
%   and every later path is truncated at that edge, silently, and the
%   truncated prefix is then reported as though its last node were a root.
%   Visited-edge state is per-traversal, but the work it gates is per-PATH.
%
%   THE INSTANCE. railway / d_brake_max on the rebuilt corpus. 15 distinct
%   roots reach d_brake_max along 33 simple paths; 11 of those roots are
%   reconvergent (C_aero x3, P_panto x3, a_roll x3, eta_drive x3, m_car x3,
%   m_loco x3, n_cars x3, f_contam x2, i_grad x2, k_adh x2, mu_dry x2). The
%   domain has NO parallel edges, so every loss is attributable to the
%   visited-edge rule alone. query_backward returns 17 of the 33 — 48 % of
%   the dependency structure is dropped, and because the dropped paths are
%   the later ones the loss is systematic in traversal order, not random.
%
%   GROUND TRUTH — 33, and where it comes from.
%   NUMBERS_OF_RECORD.md:438-498 records 33 / 17 / 16 lost. This file does
%   NOT trust that number on the strength of the record: count_simple_paths()
%   below re-derives it from railway_etcs_braking_mms.json by independent
%   depth-first enumeration over the relation-induced edge set, and the test
%   asserts the re-derived count agrees with the recorded 33 before using it.
%   Neither figure is read back out of query_backward.
%
%   SUBSTRATE-FREE BY DESIGN. The graph is built directly from the scenario's
%   consistency_relations rather than by running mmscore.prop.runScenario.
%   The defect is in graph traversal, not in propagation: query_backward sees
%   only .source_id / .target_id / .blocked, so routing through the iFS core
%   would exercise identical code while adding a CORA + Optimization-Toolbox
%   dependency and burying a structural claim under numerics. Building the
%   edge set here also keeps the ground truth and the subject independent.

    fprintf('\n=== path completeness: railway / d_brake_max ===\n');
    npass = 0; nfail = 0;

    % --- Recorded figures (NUMBERS_OF_RECORD.md:438-498) ------------------
    EXPECT_PATHS  = 33;
    EXPECT_ROOTS  = 15;
    EXPECT_RECONV = 11;

    json_path = fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', ...
                         'railway_etcs_braking_mms.json');
    target = 'd_brake_max';

    [edges, symbols] = relation_edges(json_path); %#ok<ASGLU>

    % --- Independent ground truth, re-derived from the corpus data --------
    [n_struct, n_roots, n_reconv] = count_simple_paths(edges, target);

    [npass, nfail] = tally(n_struct == EXPECT_PATHS, npass, nfail, ...
        sprintf(['ground truth: independent enumeration gives %d simple ' ...
                 'paths (record: %d)'], n_struct, EXPECT_PATHS));
    [npass, nfail] = tally(n_roots == EXPECT_ROOTS, npass, nfail, ...
        sprintf('ground truth: %d distinct roots (record: %d)', ...
                n_roots, EXPECT_ROOTS));
    [npass, nfail] = tally(n_reconv == EXPECT_RECONV, npass, nfail, ...
        sprintf('ground truth: %d reconvergent roots (record: %d)', ...
                n_reconv, EXPECT_RECONV));

    % --- The assertion under test -----------------------------------------
    graph = build_graph(edges);
    [sources, paths] = query_backward(graph, target);

    fprintf(['   query_backward returned %d paths over %d source entries; ' ...
             'structure has %d paths from %d roots\n'], ...
            numel(paths), numel(sources), n_struct, n_roots);

    [npass, nfail] = tally(numel(paths) == n_struct, npass, nfail, ...
        sprintf(['query_backward returns EVERY structural path ' ...
                 '(expect %d, got %d — %d dropped)'], ...
                n_struct, numel(paths), n_struct - numel(paths)));

    % Every root must still be reachable, and no path may be truncated: a
    % truncated prefix surfaces as a "root" that is not a real root, so the
    % distinct-root set is a second, independent witness of the same defect.
    real_roots = root_set(edges, target);
    got_roots  = unique(sources);
    spurious   = setdiff(got_roots, real_roots);
    missing    = setdiff(real_roots, got_roots);

    [npass, nfail] = tally(isempty(spurious), npass, nfail, ...
        sprintf(['no truncated prefix is reported as a root ' ...
                 '(%d spurious: %s)'], numel(spurious), join_ids(spurious)));
    [npass, nfail] = tally(isempty(missing), npass, nfail, ...
        sprintf('every real root is reached (%d missing: %s)', ...
                numel(missing), join_ids(missing)));

    fprintf('--- test_path_completeness_railway: %d passed, %d failed ---\n', ...
            npass, nfail);
end


% ---------------------------------------------------------------------------
% ground truth — independent of query_backward
% ---------------------------------------------------------------------------

function [n_paths, n_roots, n_reconv] = count_simple_paths(edges, target)
%COUNT_SIMPLE_PATHS  Enumerate simple backward paths to TARGET by DFS.
%   Parallel edges count as distinct paths. A node already on the current
%   chain is not re-entered (simple paths only), which is the same
%   cycle-avoidance a correct traversal must use, but the visited set here is
%   PER PATH rather than global — that difference is precisely the defect.
    roots = {};
    n_paths = 0;
    [n_paths, roots] = walk(edges, target, {target}, n_paths, roots);

    uniq = unique(roots);
    n_roots = numel(uniq);
    n_reconv = 0;
    for i = 1:numel(uniq)
        if sum(strcmp(roots, uniq{i})) > 1
            n_reconv = n_reconv + 1;
        end
    end
end


function [n_paths, roots] = walk(edges, node, chain, n_paths, roots)
    parents = edges(strcmp(edges(:, 2), node), 1);
    extended = false;
    for i = 1:numel(parents)
        p = parents{i};
        if any(strcmp(chain, p))
            continue;   % would close a cycle
        end
        extended = true;
        [n_paths, roots] = walk(edges, p, [chain, {p}], n_paths, roots);
    end
    if ~extended
        n_paths = n_paths + 1;
        roots{end+1} = node; %#ok<AGROW>
    end
end


function r = root_set(edges, target)
%ROOT_SET  Nodes with no incoming edge that can reach TARGET backwards.
    [~, ~, ~] = deal(0, 0, 0); %#ok<ASGLU>
    seen = {target};
    frontier = {target};
    while ~isempty(frontier)
        node = frontier{1};
        frontier = frontier(2:end);
        parents = edges(strcmp(edges(:, 2), node), 1);
        for i = 1:numel(parents)
            if ~any(strcmp(seen, parents{i}))
                seen{end+1} = parents{i}; %#ok<AGROW>
                frontier{end+1} = parents{i}; %#ok<AGROW>
            end
        end
    end
    r = {};
    for i = 1:numel(seen)
        if ~any(strcmp(edges(:, 2), seen{i})) && ~strcmp(seen{i}, target)
            r{end+1} = seen{i}; %#ok<AGROW>
        end
    end
    r = unique(r);
end


% ---------------------------------------------------------------------------
% corpus -> edge list
% ---------------------------------------------------------------------------

function [edges, symbols] = relation_edges(json_path)
%RELATION_EDGES  {source_symbol, target_symbol} for every consistency relation.
    raw = jsondecode(fileread(json_path));
    if iscell(raw), sc = raw{1}; else, sc = raw(1); end

    % element id -> symbol
    ids = {}; syms = {};
    models = as_cell(sc.models);
    for m = 1:numel(models)
        els = as_cell(models{m}.elements);
        for e = 1:numel(els)
            ids{end+1}  = els{e}.id;     %#ok<AGROW>
            syms{end+1} = els{e}.symbol; %#ok<AGROW>
        end
    end
    symbols = syms;

    rels = as_cell(sc.consistency_relations);
    edges = cell(numel(rels), 2);
    for r = 1:numel(rels)
        edges{r, 1} = syms{strcmp(ids, rels{r}.from_element_id)};
        edges{r, 2} = syms{strcmp(ids, rels{r}.to_element_id)};
    end
end


function c = as_cell(x)
%AS_CELL  jsondecode yields a struct array when entries share a schema and a
%   cell array when they do not. Normalise to cell so callers index uniformly.
    if iscell(x)
        c = x;
    else
        c = arrayfun(@(k) x(k), 1:numel(x), 'UniformOutput', false);
    end
end


function graph = build_graph(edges)
    graph = trace_graph_init();
    z_ref = struct('c', 0, 'G', 1);
    for k = 1:size(edges, 1)
        ev = trace_event(edges{k, 1}, edges{k, 2}, 'parametric', 1, 0, z_ref, k);
        graph = trace_graph_add_event(graph, ev);
    end
end


function r = mmscore_repo_root()
    r = fileparts(fileparts(mfilename('fullpath')));
end


function s = join_ids(c)
    if isempty(c), s = '-'; else, s = strjoin(c(:)', ', '); end
end


function [np, nf] = tally(ok, np, nf, name)
    if ok, np = np + 1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf + 1; fprintf('   [FAIL] %s\n', name);
    end
end
