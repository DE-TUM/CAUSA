function report = check_scoping_consistency(scenario, S, options)
% CHECK_SCOPING_CONSISTENCY  Pre-flight scoping conflict checker.
%
% report = check_scoping_consistency(scenario, S)
%
% The checker reuses build_relation_dispatch to approximate the incoming
% generator row for each relation, evaluates the active scoping rule, and
% reports relations/paths that would be blocked before the runtime pipeline
% starts.

    if nargin < 3
        options = struct();
    end

    model_opts = get_option(options, 'model_opts', struct());
    model_opts = default_model_opts(model_opts);

    models = model_aggregation(scenario.uncertainties, scenario.model_defs, model_opts);
    global_widths = zeros(numel(scenario.symbols), 1);
    for u_idx = 1:numel(scenario.uncertainties)
        uncertainty = scenario.uncertainties(u_idx);
        global_widths(uncertainty.global_row) = ...
            sum(abs(uncertainty.Z.G(uncertainty.global_row, :)));
    end
    conflicts = empty_conflict();
    undefined = empty_conflict();          % OD2: undefined gate outcomes, not conflicts
    errors = empty_error();
    S = mark_malformed_rules(S, scenario);
    rule_conflicts = find_rule_conflicts(S, scenario);

    for r = 1:numel(scenario.relations)
        rel = scenario.relations(r);
        src_model = models(rel.source_model_index);
        tgt_model = models(rel.target_model_index);

        try
            [~, F, ~, dispatch_notes] = build_relation_dispatch( ...
                rel, src_model.Z, tgt_model.Z, scenario.symbols, global_widths);
            G_row = F * src_model.Z.G;
            [allowed, ~, gate_status] = check_allowed( ...
                rel.target_symbol, S, G_row, rel.source_symbol);
            switch classify_gate(allowed, gate_status)
                case 'conflict'
                    conflicts(end+1) = make_conflict( ... %#ok<AGROW>
                        scenario, rel, r, G_row, dispatch_notes, S);
                case 'undefined'
                    undefined(end+1) = make_conflict( ... %#ok<AGROW>
                        scenario, rel, r, G_row, dispatch_notes, S);
            end
        catch ME
            errors(end+1) = make_error(rel, r, ME); %#ok<AGROW>
        end
    end

    report = struct();
    report.conflicts = drop_empty(conflicts);
    report.rule_conflicts = rule_conflicts;
    report.errors = drop_empty(errors);
    report.undefined = drop_empty(undefined);
    report.target_conflicts = group_conflicts_by_target(report.conflicts);
    report.summary = struct();
    report.summary.num_relations = numel(scenario.relations);
    report.summary.num_conflicts = numel(report.conflicts);
    report.summary.num_conflicting_targets = numel(report.target_conflicts);
    report.summary.num_conflict_paths = count_conflict_paths(report.conflicts);
    report.summary.num_rule_conflicts = numel(report.rule_conflicts);
    report.summary.num_errors = numel(report.errors);
    report.summary.num_undefined = numel(report.undefined);
end

function conflict = make_conflict(scenario, rel, relation_index, G_row, dispatch_notes, S)
    conflict = struct();
    conflict.relation_index = relation_index;
    conflict.relation_id = rel.id;
    conflict.source_symbol = rel.source_symbol;
    conflict.target_symbol = rel.target_symbol;
    conflict.upr_type = rel.upr_type;
    paths = paths_to_edge(scenario, rel);
    conflict.path = path_nodes(paths);       % Backward-compatible node-only view.
    conflict.paths = paths;                  % Rich Task-3 path report.
    conflict.path_count = numel(paths);
    conflict.g_norm = norm(G_row);
    conflict.block_reason = block_reason( ...
        rel.target_symbol, S, G_row, rel.source_symbol);
    conflict.dispatch = dispatch_notes;
    conflict.rule_summary = rule_summary_for_target(S, rel.target_symbol);
    conflict.message = sprintf('%d incoming path(s) violate scoping rule for %s. %s', ...
        conflict.path_count, rel.target_symbol, conflict.block_reason.message);
end

function paths = paths_to_edge(scenario, terminal_rel)
    upstream_paths = upstream_paths_to(scenario, terminal_rel.source_symbol, {});
    terminal_edge = relation_edge(terminal_rel);
    if isempty(upstream_paths)
        paths = make_path_reports({terminal_rel.source_symbol, terminal_rel.target_symbol}, terminal_edge);
        return;
    end

    paths = empty_path();
    for i = 1:numel(upstream_paths)
        nodes = [upstream_paths(i).nodes, {terminal_rel.target_symbol}];
        edges = [upstream_paths(i).edges, terminal_edge];
        paths(end+1) = make_path_reports(nodes, edges); %#ok<AGROW>
    end
end

function paths = upstream_paths_to(scenario, target_symbol, seen_edges)
    incoming = incoming_relations(scenario, target_symbol);
    if isempty(incoming)
        paths = make_path_reports({target_symbol}, empty_edge());
        return;
    end

    paths = empty_path();
    for i = 1:numel(incoming)
        rel = incoming(i);
        edge_key = relation_key(rel);
        if ismember(edge_key, seen_edges)
            continue;
        end

        parent_paths = upstream_paths_to(scenario, rel.source_symbol, [seen_edges, {edge_key}]);
        edge = relation_edge(rel);
        for j = 1:numel(parent_paths)
            nodes = [parent_paths(j).nodes, {rel.target_symbol}];
            edges = [parent_paths(j).edges, edge];
            paths(end+1) = make_path_reports(nodes, edges); %#ok<AGROW>
        end
    end

    if isempty(paths)
        paths = make_path_reports({target_symbol}, empty_edge());
    end
end

function rels = incoming_relations(scenario, target_symbol)
    rels = scenario.relations([]);
    for k = 1:numel(scenario.relations)
        rel = scenario.relations(k);
        if strcmp(rel.target_symbol, target_symbol)
            rels(end+1) = rel; %#ok<AGROW>
        end
    end
end

function key = relation_key(rel)
    key = sprintf('%s:%s->%s', rel.id, rel.source_symbol, rel.target_symbol);
end

function edge = relation_edge(rel)
    edge = struct();
    edge.relation_id = rel.id;
    edge.source_symbol = rel.source_symbol;
    edge.target_symbol = rel.target_symbol;
    edge.upr_type = rel.upr_type;
    if isfield(rel, 'description')
        edge.description = rel.description;
    else
        edge.description = '';
    end
end

function edge = empty_edge()
    edge = struct( ...
        'relation_id', {}, ...
        'source_symbol', {}, ...
        'target_symbol', {}, ...
        'upr_type', {}, ...
        'description', {});
end

function path = empty_path()
    path = struct( ...
        'source_symbol', {}, ...
        'target_symbol', {}, ...
        'nodes', {}, ...
        'edges', {}, ...
        'length', {}, ...
        'text', {});
end

function path = make_path_reports(nodes, edges)
    path = empty_path();
    path(1).source_symbol = nodes{1};
    path(1).target_symbol = nodes{end};
    path(1).nodes = nodes;
    path(1).edges = edges;
    path(1).length = numel(edges);
    path(1).text = format_path(nodes, edges);
end

function nodes = path_nodes(paths)
    nodes = cell(1, numel(paths));
    for i = 1:numel(paths)
        nodes{i} = paths(i).nodes;
    end
end

function text = format_path(nodes, edges)
    if isempty(edges)
        text = nodes{1};
        return;
    end

    parts = cell(1, 2 * numel(edges) + 1);
    parts{1} = nodes{1};
    for i = 1:numel(edges)
        parts{2*i} = sprintf('--%s/%s-->', edges(i).relation_id, edges(i).upr_type);
        parts{2*i + 1} = nodes{i + 1};
    end
    text = strjoin(parts, ' ');
end

function summary = rule_summary_for_target(S, target_symbol)
    summary = struct('kind', 'none', 'predicate', [], 'epsilon', [], 'E_free', false);
    if isstruct(S) && isfield(S, 'rules') && isstruct(S.rules) ...
            && isfield(S.rules, target_symbol)
        pred = S.rules.(target_symbol);
        summary.kind = 'predicate';
        summary.predicate = pred;
        if isfield(pred, 'epsilon')
            summary.epsilon = pred.epsilon;
        end
        return;
    end
    if isstruct(S) && isfield(S, 'E_free') && ismember(target_symbol, S.E_free)
        summary.kind = 'E_free';
        summary.E_free = true;
    elseif isstruct(S) && isfield(S, 'epsilon') && isfinite(S.epsilon)
        summary.kind = 'global_epsilon';
        summary.epsilon = S.epsilon;
    end
end

function err = make_error(rel, relation_index, ME)
    err = struct();
    err.relation_index = relation_index;
    err.relation_id = rel.id;
    err.source_symbol = rel.source_symbol;
    err.target_symbol = rel.target_symbol;
    err.upr_type = rel.upr_type;
    err.message = ME.message;
end

function conflicts = find_rule_conflicts(S, scenario)
    conflicts = empty_rule_conflict();
    if ~isstruct(S) || ~isfield(S, 'rules') || ~isstruct(S.rules)
        return;
    end

    % Task 3 / case 2.b:
    % Detect rule-to-rule tension along model-structure edges. If a source
    % symbol is allowed to carry more uncertainty than the directly
    % downstream target allows, the pair is potentially inconsistent.
    for r = 1:numel(scenario.relations)
        rel = scenario.relations(r);
        source_bound = rule_bound_for_symbol(S, rel.source_symbol);
        target_bound = rule_bound_for_symbol(S, rel.target_symbol);

        if ~source_bound.is_explicit || ~target_bound.is_explicit
            continue;
        end

        if source_bound.is_unknown || target_bound.is_unknown
            continue;
        end

        if ~isfinite(source_bound.epsilon) || ~isfinite(target_bound.epsilon)
            continue;
        end

        if source_bound.epsilon <= target_bound.epsilon
            continue;
        end

        conflicts(end+1) = struct( ... %#ok<AGROW>
            'attribute', rel.source_symbol, ...
            'target_symbols', {{rel.source_symbol, rel.target_symbol}}, ...
            'epsilons', [source_bound.epsilon, target_bound.epsilon], ...
            'relation_index', r, ...
            'relation_id', rel.id, ...
            'source_symbol', rel.source_symbol, ...
            'target_symbol', rel.target_symbol, ...
            'upr_type', rel.upr_type, ...
            'source_bound', source_bound, ...
            'target_bound', target_bound, ...
            'message', sprintf(['Rule conflict along %s -> %s: source rule allows ' ...
                'uncertainty norm <= %.6g, but target rule allows only <= %.6g.'], ...
                rel.source_symbol, rel.target_symbol, ...
                source_bound.epsilon, target_bound.epsilon));
    end
end

function bound = rule_bound_for_symbol(S, symbol)
    bound = struct( ...
        'symbol', symbol, ...
        'kind', 'none', ...
        'epsilon', Inf, ...
        'predicate', [], ...
        'is_explicit', false, ...
        'is_unknown', false);

    if ~isstruct(S) || ~isfield(S, 'rules') || ~isstruct(S.rules) ...
            || ~isfield(S.rules, symbol)
        return;
    end

    pred = S.rules.(symbol);
    pred_bound = rule_uncertainty_bound(pred);
    bound.kind = pred_bound.kind;
    bound.epsilon = pred_bound.epsilon;
    bound.predicate = pred;
    bound.is_explicit = true;
    bound.is_unknown = pred_bound.is_unknown;
end

function bound = rule_uncertainty_bound(pred)
    bound = struct('kind', 'unknown', 'epsilon', Inf, 'is_unknown', true);
    if ~isstruct(pred) || ~isfield(pred, 'type')
        return;
    end

    switch pred.type
        case 'uncertainty_free'
            bound.kind = 'zero';
            bound.epsilon = 0;
            bound.is_unknown = false;

        case 'norm_threshold'
            bound.kind = 'bounded';
            bound.epsilon = pred.epsilon;
            bound.is_unknown = false;

        case 'conjunction'
            child_bounds = child_rule_bounds(pred.children);
            if any([child_bounds.is_unknown])
                return;
            end
            [eps_min, idx] = min([child_bounds.epsilon]);
            bound.kind = sprintf('conjunction:%s', child_bounds(idx).kind);
            bound.epsilon = eps_min;
            bound.is_unknown = false;

        case 'disjunction'
            child_bounds = child_rule_bounds(pred.children);
            if any([child_bounds.is_unknown])
                return;
            end
            [eps_max, idx] = max([child_bounds.epsilon]);
            bound.kind = sprintf('disjunction:%s', child_bounds(idx).kind);
            bound.epsilon = eps_max;
            bound.is_unknown = false;

        case 'negation'
            % A negated bound is not representable as one maximum norm.
            bound.kind = 'negation_unknown';
    end
end

function bounds = child_rule_bounds(children)
    bounds = repmat(struct('kind', 'unknown', 'epsilon', Inf, 'is_unknown', true), ...
        1, numel(children));
    for i = 1:numel(children)
        bounds(i) = rule_uncertainty_bound(children{i});
    end
end

function conflicts = empty_rule_conflict()
    conflicts = struct( ...
        'attribute', {}, ...
        'target_symbols', {}, ...
        'epsilons', {}, ...
        'relation_index', {}, ...
        'relation_id', {}, ...
        'source_symbol', {}, ...
        'target_symbol', {}, ...
        'upr_type', {}, ...
        'source_bound', {}, ...
        'target_bound', {}, ...
        'message', {});
end

function conflicts = empty_conflict()
    conflicts = struct( ...
        'relation_index', {}, ...
        'relation_id', {}, ...
        'source_symbol', {}, ...
        'target_symbol', {}, ...
        'upr_type', {}, ...
        'path', {}, ...
        'paths', {}, ...
        'path_count', {}, ...
        'g_norm', {}, ...
        'block_reason', {}, ...
        'dispatch', {}, ...
        'rule_summary', {}, ...
        'message', {});
end

function errors = empty_error()
    errors = struct( ...
        'relation_index', {}, ...
        'relation_id', {}, ...
        'source_symbol', {}, ...
        'target_symbol', {}, ...
        'upr_type', {}, ...
        'message', {});
end

function groups = group_conflicts_by_target(conflicts)
    groups = struct( ...
        'target_symbol', {}, ...
        'rule_summary', {}, ...
        'conflict_indices', {}, ...
        'paths', {}, ...
        'path_count', {}, ...
        'message', {});

    for i = 1:numel(conflicts)
        target = conflicts(i).target_symbol;
        idx = find(strcmp({groups.target_symbol}, target), 1, 'first');
        if isempty(idx)
            groups(end+1) = struct( ... %#ok<AGROW>
                'target_symbol', target, ...
                'rule_summary', conflicts(i).rule_summary, ...
                'conflict_indices', i, ...
                'paths', conflicts(i).paths, ...
                'path_count', conflicts(i).path_count, ...
                'message', '');
            idx = numel(groups);
        else
            groups(idx).conflict_indices(end+1) = i;
            groups(idx).paths = [groups(idx).paths, conflicts(i).paths];
            groups(idx).path_count = groups(idx).path_count + conflicts(i).path_count;
        end
        groups(idx).message = sprintf('%d incoming path(s) detected. Conflict with scoping rule for %s.', ...
            groups(idx).path_count, target);
    end
end

function n = count_conflict_paths(conflicts)
    n = 0;
    for i = 1:numel(conflicts)
        if isfield(conflicts(i), 'path_count')
            n = n + conflicts(i).path_count;
        end
    end
end

function items = drop_empty(items)
    if numel(items) > 1 && isempty(items(1).relation_id)
        items = items(2:end);
    end
end

function opts = default_model_opts(opts)
    if ~isfield(opts, 'reduce')
        opts.reduce = false;
    end
    if ~isfield(opts, 'reduceMethod')
        opts.reduceMethod = 'girard';
    end
    if ~isfield(opts, 'reduceOrder')
        opts.reduceOrder = 200;
    end
    if ~isfield(opts, 'verbose')
        opts.verbose = false;
    end
end

function value = get_option(opts, field_name, default_value)
    if isfield(opts, field_name)
        value = opts.(field_name);
    else
        value = default_value;
    end
end
