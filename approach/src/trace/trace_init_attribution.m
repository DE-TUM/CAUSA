function graph = trace_init_attribution(graph, Z_M, source_names, col_ranges)
% TRACE_INIT_ATTRIBUTION  Initialises A^(0) from a stacked generator matrix.
%
% Must be called BEFORE the first UPR, once per model whose attribution will
% be tracked. Stores A^(0) in graph.attribution keyed by each state dimension.
%
% graph        : trace graph struct (returned with .attribution field populated)
% Z_M          : zonotope struct with .c (n x 1) and .G (n x gamma) fields.
%                May be a wrapped uncertainty (has .dim_labels) or a plain struct.
%                If a wrapped uncertainty, pass u_M.Z as this argument and
%                u_M.dim_labels will be read from the struct automatically.
%                NOTE: pass the zonotope BEFORE reduction is applied — see below.
% source_names : cell array of s strings — one name per original uncertainty source
% col_ranges   : cell array of s int pairs {[start,end], ...} — generator column
%                ranges in Z_M.G belonging to each source (from model_aggregation
%                stacking order: source i owns cols sum(p_1..p_{i-1})+1 : sum(p_1..p_i))
%
% Computes A^(0) as an n x s matrix where:
%   A^(0)(d, i) = per-row L2 norm of source i's generator block in row d
%               = sqrt(sum(Z_M.G(d, col_ranges{i}(1):col_ranges{i}(2)).^2))
%
% This captures the initial uncertainty magnitude attributed to each source
% in each state dimension. It is preserved under affine maps: after Z_new = F*Z+f,
% the propagated attribution is A^(1) = F * A^(0) (see propagation_wrapper.m).
%
% IMPORTANT — pre-reduction vs post-reduction:
%   A^(0) is computed from the generator columns AS PASSED to this function.
%   If model_aggregation has already applied reduce(), the column-to-source
%   mapping is destroyed and the attribution will be approximate.
%   ALWAYS call trace_init_attribution with the pre-reduction generator matrix.
%   See docs/phase2_attribution_spec.md, Section 2 for the open research question.

    if nargin < 4
        error('trace_init_attribution requires 4 arguments: graph, Z_M, source_names, col_ranges');
    end

    % Accept wrapped uncertainty (has .Z subfield) or plain struct.
    % Keep any dim_labels from the wrapper before unwrapping Z_M.
    if isfield(Z_M, 'Z')
        if isfield(Z_M, 'dim_labels')
            wrapper_dim_labels = Z_M.dim_labels;
        else
            wrapper_dim_labels = {};
        end
        Z_M = Z_M.Z;
    else
        wrapper_dim_labels = {};
    end

    n = size(Z_M.c, 1);
    s = numel(source_names);

    if numel(col_ranges) ~= s
        error('col_ranges must have the same number of entries as source_names (%d)', s);
    end

    % Initialise attribution struct if not present
    if ~isfield(graph, 'attribution')
        graph.attribution = struct();
    end

    % Build A^(0): n x s
    A0 = zeros(n, s);
    for i = 1:s
        c1 = col_ranges{i}(1);
        c2 = col_ranges{i}(2);
        if c2 > size(Z_M.G, 2)
            error('col_ranges{%d} = [%d,%d] exceeds generator matrix width (%d columns)', ...
                  i, c1, c2, size(Z_M.G, 2));
        end
        G_block  = Z_M.G(:, c1:c2);
        A0(:, i) = sqrt(sum(G_block.^2, 2));   % per-row L2 norm
    end

    % Extract state dimension names
    if ~isempty(wrapper_dim_labels) && numel(wrapper_dim_labels) == n
        dim_names = wrapper_dim_labels;
    elseif isfield(Z_M, 'dim_labels') && numel(Z_M.dim_labels) == n
        dim_names = Z_M.dim_labels;
    else
        dim_names = arrayfun(@(i) sprintf('d_%d', i), 1:n, 'UniformOutput', false);
    end

    % Store A^(0) for each state dimension
    % Phase 2: each dimension starts with the same A^(0); UPRs update per target_dim
    for d = 1:n
        safe_name = matlab_field_name(dim_names{d});
        graph.attribution.(safe_name) = A0;
    end

    % Store source names for query results
    graph.attribution_source_names = source_names;
end

function safe = matlab_field_name(name)
% Convert a dimension name string to a valid MATLAB struct field name.
% Replaces non-alphanumeric characters with underscores.
    safe = regexprep(name, '[^a-zA-Z0-9_]', '_');
    if ~isempty(safe) && ~isletter(safe(1))
        safe = ['d_' safe];
    end
end
