function graph = trace_graph_add_event(graph, event)
% TRACE_GRAPH_ADD_EVENT  Adds a trace event as a directed edge source_id → target_id.
%
% Inserts source_id and target_id into graph.nodes if not already present,
% then appends the event to graph.edges.

    if ~ismember(event.source_id, graph.nodes)
        graph.nodes{end+1} = event.source_id;
    end
    if ~ismember(event.target_id, graph.nodes)
        graph.nodes{end+1} = event.target_id;
    end
    graph.edges{end+1} = event;
end
