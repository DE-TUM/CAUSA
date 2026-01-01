function events = query_blocked(graph, source_id)
% QUERY_BLOCKED  Return blocked trace events, optionally from a source frontier.
%
% query_blocked(graph) returns every blocked edge in the trace graph.
% query_blocked(graph, source_id) traverses only unblocked edges from source_id
% and returns blocked frontier edges reachable from that source.

    if nargin < 2
        source_id = '';
    end

    events = struct( ...
        'source_id', {}, ...
        'target_id', {}, ...
        'upr_type', {}, ...
        'timestamp', {}, ...
        'path', {}, ...
        'block_reason', {});

    if isempty(source_id)
        for k = 1:numel(graph.edges)
            e = graph.edges{k};
            if e.blocked
                events(end+1) = summarize_blocked_event(e, {}); 
            end
        end
        return;
    end

    visited = {};
    queue_nodes = {source_id};
    queue_paths = {{source_id}};

    while ~isempty(queue_nodes)
        current = queue_nodes{1};
        path = queue_paths{1};
        queue_nodes = queue_nodes(2:end);
        queue_paths = queue_paths(2:end);

        if ismember(current, visited)
            continue;
        end
        visited{end+1} = current; 

        for k = 1:numel(graph.edges)
            e = graph.edges{k};
            if ~strcmp(e.source_id, current)
                continue;
            end
            next_path = [path, {e.target_id}]; 
            if e.blocked
                events(end+1) = summarize_blocked_event(e, next_path); 
            elseif ~ismember(e.target_id, visited)
                queue_nodes{end+1} = e.target_id; 
                queue_paths{end+1} = next_path; 
            end
        end
    end
end

function summary = summarize_blocked_event(e, path)
    summary = struct();
    summary.source_id = e.source_id;
    summary.target_id = e.target_id;
    summary.upr_type = e.upr_type;
    summary.timestamp = e.timestamp;
    summary.path = path;
    if isfield(e, 'block_reason')
        summary.block_reason = e.block_reason;
    else
        summary.block_reason = struct();
    end
end

