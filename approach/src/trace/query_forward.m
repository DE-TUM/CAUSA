function targets = query_forward(graph, source_id)
% QUERY_FORWARD  fwd(source_id): all node IDs reachable from source_id via BFS.
%
% Traverses directed edges source_id → target_id.
% Returns targets as a cell array of strings; source_id itself is not included.

    visited = {};
    queue   = {source_id};
    while ~isempty(queue)
        current = queue{1};
        queue   = queue(2:end);
        for k = 1:numel(graph.edges)
            e = graph.edges{k};
            if isfield(e, 'blocked') && e.blocked
                continue;
            end
            if strcmp(e.source_id, current) && ~ismember(e.target_id, visited)
                visited{end+1} = e.target_id;  %#ok<AGROW>
                queue{end+1}   = e.target_id;  %#ok<AGROW>
            end
        end
    end
    targets = visited;
end
