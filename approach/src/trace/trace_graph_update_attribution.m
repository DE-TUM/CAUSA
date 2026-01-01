function graph = trace_graph_update_attribution(graph, dim_name, A_new)
% TRACE_GRAPH_UPDATE_ATTRIBUTION  Stores A^(k+1) for a given state dimension.
%
% ===================================================================
%  FROZEN INTERFACE CONTRACT (MMSCORE Phase 1) — do not change the
%  signature. This is the engine-agnostic seam the scoping BT and the
%  ICSA attribution both target: it moves a matrix A under a linear map
%  F (A_new = F*A_old) and touches no CZ internals. The Phase-2 mms.prop
%  driver supplies F (from the iFS edge's AffineMap) and the seed A^(0)
%  (from mms.rep.CZ generator columns). Freezing it lets students and the
%  eval build against a stable base. See icsa-migration-analysis §5.3.
% ===================================================================
%
% graph    : trace graph struct (returned with updated .attribution field)
% dim_name : string — name of the target dimension being updated
% A_new    : n x s matrix — updated attribution after applying UPR transform F:
%              A_new = F * A_old
%
% Dimensions in E_free are never passed here (the scoping gate in
% propagation_wrapper blocks the call before attribution is updated).

    if ~isfield(graph, 'attribution')
        graph.attribution = struct();
    end

    safe_name = regexprep(dim_name, '[^a-zA-Z0-9_]', '_');
    if ~isempty(safe_name) && ~isletter(safe_name(1))
        safe_name = ['d_' safe_name];
    end

    graph.attribution.(safe_name) = A_new;
end
