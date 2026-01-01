function A = trace_graph_get_attribution(graph, dim_name)
% TRACE_GRAPH_GET_ATTRIBUTION  Retrieves A^(k) for a given state dimension.
%
% graph    : trace graph struct (must have been initialised with trace_init_attribution)
% dim_name : string — name of the state dimension to query
%
% Returns A^(k) (n x s matrix) if the dimension has been attributed,
% or [] if not yet set (e.g., before trace_init_attribution has been called
% for this dimension, or if it is in E_free and was never propagated into).

    if ~isfield(graph, 'attribution')
        A = [];
        return;
    end

    safe_name = regexprep(dim_name, '[^a-zA-Z0-9_]', '_');
    if ~isempty(safe_name) && ~isletter(safe_name(1))
        safe_name = ['d_' safe_name];
    end

    if isfield(graph.attribution, safe_name)
        A = graph.attribution.(safe_name);
    else
        A = [];
    end
end
