function [sources, paths, path_relations] = query_backward(graph, target_id)
% QUERY_BACKWARD  bwd(target_id): all root sources and paths leading to target_id.
%
% Walks reversed edges (target <- source) and returns every EDGE-SIMPLE
% backward path from a root to target_id.
%
% sources : cell array of strings — root node IDs (nodes with no incoming edges)
% paths   : cell array of cell arrays — each entry is a forward-order sequence
%           of node ID strings from a root to target_id
% path_relations : cell array of cell arrays — the RELATION ID of each edge
%           along the corresponding path, in the same forward order, so
%           path_relations{i}{end} is the relation that writes the target.
%           Callers need this to tell two paths that are separate
%           DETERMINATIONS of the target (different relations — combine by
%           intersection) from two paths that are additive PARTS of one n-ary
%           relation (same relation — combine by coherent sum). See
%           SEMANTICS.md §6 and query_backward_weighted. Edges on graphs that
%           carry no relation id get a synthetic per-edge id, which keeps
%           distinct edges in distinct groups.
%
% sources and paths are PARALLEL: entry i is the root of path i. A root
% reached along several paths therefore appears once per path. That is a
% faithful report of the structure and is NOT double counting on its own —
% query_backward_weighted groups these entries by source before attributing,
% so one physical source is attributed once (SEMANTICS.md §2).
%
% VISITED STATE IS PER PATH, NOT GLOBAL.
%   Each queued path carries its own set of used edges. A shared edge can
%   therefore be traversed by every path that needs it, which is the normal
%   case in a reconvergent graph: several roots fan into one downstream chain.
%   The previous implementation kept ONE visited_edges set for the whole
%   traversal, so the first path to reach a shared edge consumed it and every
%   later path was truncated there — silently, and the truncated prefix was
%   then reported as a root. On the rebuilt corpus that dropped 21 of 202
%   paths and invented 6 roots that do not exist (NUMBERS_OF_RECORD.md §5).
%
% CYCLES terminate on the same per-path state. A cyclic walk must eventually
%   re-enter an edge it has already used on this path, and that edge is
%   refused, so every walk is finite and the returned set is exactly the
%   EDGE-SIMPLE backward paths. A path that dies because all of the current
%   node's incoming edges are already on it has NOT reached a root — it is a
%   dead end inside a cycle — and is discarded rather than reported. Edge
%   simplicity (not node simplicity) is the right rule here: a node may
%   legitimately be re-entered by a different relation, and forbidding that
%   would drop real paths.
%
% EDGE IDENTITY IS THE RELATION, NOT THE NODE PAIR.
%   Edges are keyed by relation id where the graph carries one, falling back
%   to the edge's position in graph.edges. Keying by 'source->target' — as
%   this function used to — makes two PARALLEL relations between the same
%   pair of nodes collide, so one of them becomes untraversable. Relation ids
%   also keep the key stable across graph rebuilds and readable in
%   diagnostics. An n-ary relation that emits one edge per upstream symbol
%   shares a relation id across those edges; they stay distinct because the
%   endpoints are part of the key.
%
% ROOT CONTRACT, ENFORCED.
%   A node is reported as a root only if it has no unblocked incoming edge,
%   and that is re-checked on every returned source before returning. See
%   tests/test_root_set_correctness.m.

    sources        = {};
    paths          = {};
    path_relations = {};

    if ~isfield(graph, 'edges') || isempty(graph.edges)
        return;
    end

    % Pre-compute edge keys and the unblocked in-edge index once: the walk
    % below revisits the edge list for every queued path.
    n_edges   = numel(graph.edges);
    keys      = cell(1, n_edges);
    rel_of    = cell(1, n_edges);
    live      = false(1, n_edges);
    tgt_of    = cell(1, n_edges);
    src_of    = cell(1, n_edges);
    for k = 1:n_edges
        e         = graph.edges{k};
        rel_of{k} = relation_id_of(e, k);
        keys{k}   = sprintf('%s|%s->%s', rel_of{k}, e.source_id, e.target_id);
        live(k)   = ~(isfield(e, 'blocked') && ~isempty(e.blocked) && e.blocked);
        tgt_of{k} = e.target_id;
        src_of{k} = e.source_id;
    end

    % Each queue entry is a reversed path, the edges it has consumed, and the
    % relations behind them (both in reverse order, flipped on emit).
    queue = {struct('nodes', {{target_id}}, 'used', {{}}, 'rels', {{}})};

    while ~isempty(queue)
        cur     = queue{1};
        queue   = queue(2:end);
        node    = cur.nodes{end};
        grew    = false;

        for k = 1:n_edges
            if ~live(k) || ~strcmp(tgt_of{k}, node)
                continue;
            end
            if any(strcmp(cur.used, keys{k}))
                continue;   % already used ON THIS PATH
            end
            grew        = true;
            nxt.nodes   = [cur.nodes, src_of(k)];
            nxt.used    = [cur.used,  keys(k)];
            nxt.rels    = [cur.rels,  rel_of(k)];
            queue{end+1} = nxt; %#ok<AGROW>
        end

        if grew || numel(cur.nodes) == 1
            continue;
        end

        % The walk stopped. It is a root only if the node genuinely has no
        % unblocked incoming edge; otherwise every in-edge is already on this
        % path and we are in a cycle dead end, which is not a source.
        if ~any(live & strcmp(tgt_of, node))
            sources{end+1}        = node;                %#ok<AGROW>
            paths{end+1}          = fliplr(cur.nodes);   %#ok<AGROW>
            path_relations{end+1} = fliplr(cur.rels);    %#ok<AGROW>
        end
    end

    assert_roots_have_no_in_edges(sources, live, tgt_of);
end


function assert_roots_have_no_in_edges(sources, live, tgt_of)
%ASSERT_ROOTS_HAVE_NO_IN_EDGES  Enforce the contract in this file's header.
%   Cheap, and it converts a silently wrong answer into a loud one: a
%   returned "root" with incoming edges is a truncated path, not a source.
    for i = 1:numel(sources)
        if any(live & strcmp(tgt_of, sources{i}))
            error('query_backward:phantomRoot', ...
                ['"%s" was returned as a root but has unblocked incoming ' ...
                 'edges, so it is a truncated path and not a source. This ' ...
                 'is the signature of per-traversal (rather than per-path) ' ...
                 'visited-edge state.'], sources{i});
        end
    end
end


function rid = relation_id_of(e, idx)
%RELATION_ID_OF  The relation an edge was induced by.
%   Used for two different things, which is why it is not combined with the
%   endpoints here:
%     - the traversal's per-path visited set keys on relation AND endpoints,
%       so one n-ary relation's several edges stay individually traversable
%       and two PARALLEL relations between the same node pair no longer
%       collide (the old 'source->target' key made one of them unreachable);
%     - callers group a source's paths by the bare relation id, because
%       edges sharing a relation are additive parts of one map.
%   A graph with no relation ids (hand-built test fixtures) gets a synthetic
%   per-edge id, which keeps every edge distinct in both roles.
    rid = '';
    if isfield(e, 'relation_id') && ~isempty(e.relation_id)
        rid = e.relation_id;
    elseif isfield(e, 'induced_by') && isstruct(e.induced_by) && ...
           isfield(e.induced_by, 'relation_id') && ~isempty(e.induced_by.relation_id)
        rid = e.induced_by.relation_id;
    end
    if isempty(rid)
        rid = sprintf('#%d', idx);
    end
end
