function reason = block_reason(target_id, S, G_row, source_id)
% block_reason  Metadata explaining why a scoping blocked propagation.
% This uses check_allowed's logic. Supports E_free, epsilon, and composed rules like conjunction/disjunction/negation.
% For composed predicates, it recursively records which child predicates passed or failed.

    if nargin < 3
        G_row = [];
    end
    if nargin < 4
        source_id = '';
    end

    g_norm = norm(G_row);

    reason = struct();
    reason.target_id = target_id;
    reason.source_id = source_id;
    reason.g_norm = g_norm;
    reason.kind = 'unknown';
    reason.message = sprintf('Propagation into %s was blocked by scoping.', target_id);

    [pred, has_predicate] = resolve_scoping_predicate(target_id, S, source_id);
    if has_predicate
        eval_info = explain_predicate(pred, G_row);

        reason.kind = 'composed_rule';
        reason.predicate = pred;
        reason.rule_evaluation = eval_info;
        if isfield(pred, 'type')
            reason.rule_type = pred.type;
            if isempty(source_id)
                reason.message = sprintf( ...
                    'Composed scoping rule "%s" was violated for %s: %s', ...
                    pred.type, target_id, eval_info.message);
            else
                reason.message = sprintf( ...
                    'Composed scoping rule "%s" was violated for %s -> %s: %s', ...
                    pred.type, source_id, target_id, eval_info.message);
            end
        else
            reason.message = sprintf( ...
                'Composed scoping rule was violated for %s: %s', ...
                target_id, eval_info.message);
        end
        return;
    end

    if isstruct(S) && isfield(S, 'E_free') && ismember(target_id, S.E_free)
        reason.kind = 'E_free';
        reason.message = sprintf( ...
            '%s is declared uncertainty-free in S.E_free.', target_id);
        return;
    end

    if isstruct(S) && isfield(S, 'epsilon') && ~isempty(G_row) && g_norm > S.epsilon
        reason.kind = 'epsilon';
        reason.epsilon = S.epsilon;
        reason.message = sprintf( ...
            'Incoming generator norm %.6g exceeds epsilon %.6g for %s.', ...
            g_norm, S.epsilon, target_id);
        return;
    end
end

function info = explain_predicate(pred, G_row)
    info = struct();
    info.type = 'unknown';
    info.passed = false;
    info.message = 'Predicate could not be evaluated.';
    info.children = {};

    if ~isstruct(pred) || ~isfield(pred, 'type')
        return;
    end

    info.type = pred.type;

    switch pred.type
        case 'uncertainty_free'
            info.passed = ~isempty(G_row) && all(G_row(:) == 0);
            label = predicate_label(pred, 'uncertainty_free');
            if info.passed
                info.message = sprintf('%s passed: incoming generators are zero.', label);
            elseif isempty(G_row)
                info.message = sprintf('%s failed: no generator row was available.', label);
            else
                info.message = sprintf( ...
                    '%s failed: incoming generators are nonzero (norm %.6g).', ...
                    label, norm(G_row));
            end

        case 'norm_threshold'
            info.passed = ~isempty(G_row) && norm(G_row) <= pred.epsilon;
            label = predicate_label(pred, 'norm_threshold');
            if info.passed
                info.message = sprintf( ...
                    '%s passed: incoming norm %.6g <= %.6g.', ...
                    label, norm(G_row), pred.epsilon);
            elseif isempty(G_row)
                info.message = sprintf( ...
                    '%s failed: no generator row was available for threshold %.6g.', ...
                    label, pred.epsilon);
            else
                info.message = sprintf( ...
                    '%s failed: incoming norm %.6g > %.6g.', ...
                    label, norm(G_row), pred.epsilon);
            end

        case 'conjunction'
            child_infos = cell(1, numel(pred.children));
            child_messages = cell(1, numel(pred.children));
            info.passed = true;
            for i = 1:numel(pred.children)
                child_infos{i} = explain_predicate(pred.children{i}, G_row);
                child_messages{i} = child_infos{i}.message;
                if ~child_infos{i}.passed
                    info.passed = false;
                end
            end
            info.children = child_infos;
            if info.passed
                info.message = sprintf('conjunction passed: %s', strjoin(child_messages, '; '));
            else
                info.message = sprintf('conjunction failed: %s', strjoin(child_messages, '; '));
            end

        case 'disjunction'
            child_infos = cell(1, numel(pred.children));
            child_messages = cell(1, numel(pred.children));
            info.passed = false;
            for i = 1:numel(pred.children)
                child_infos{i} = explain_predicate(pred.children{i}, G_row);
                child_messages{i} = child_infos{i}.message;
                if child_infos{i}.passed
                    info.passed = true;
                end
            end
            info.children = child_infos;
            if info.passed
                info.message = sprintf('disjunction passed: %s', strjoin(child_messages, '; '));
            else
                info.message = sprintf( ...
                    'disjunction failed because all alternatives failed: %s', ...
                    strjoin(child_messages, '; '));
            end

        case 'negation'
            child_info = explain_predicate(pred.child, G_row);
            info.children = {child_info};
            info.passed = ~child_info.passed;
            if info.passed
                info.message = sprintf('negation passed because child failed: %s', child_info.message);
            else
                info.message = sprintf('negation failed because child passed: %s', child_info.message);
            end

        otherwise
            info.message = sprintf('Unknown predicate type: %s.', pred.type);
    end
end

function label = predicate_label(pred, default_label)
    label = default_label;
    if isfield(pred, 'element') && ~isempty(pred.element)
        label = sprintf('%s(%s)', default_label, pred.element);
    end
end
