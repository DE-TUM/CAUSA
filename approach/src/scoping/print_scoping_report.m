function print_scoping_report(sc)
% PRINT_SCOPING_REPORT  Compact display for pre-flight scoping reports.
%
% Shows both rule-vs-model-structure conflicts and Task-3 rule-vs-rule
% conflicts along scenario relations.

    fprintf('\nPre-flight scoping consistency check:\n');
    fprintf('  relation conflicts: %d\n', sc.summary.num_conflicts);
    fprintf('  conflict paths:     %d\n', sc.summary.num_conflict_paths);
    fprintf('  rule conflicts:     %d\n', sc.summary.num_rule_conflicts);
    fprintf('  checker errors:     %d\n', sc.summary.num_errors);

    for i = 1:numel(sc.target_conflicts)
        tc = sc.target_conflicts(i);
        fprintf('  %s\n', tc.message);
        for j = 1:numel(tc.paths)
            fprintf('    %s\n', tc.paths(j).text);
        end
    end

    for i = 1:numel(sc.rule_conflicts)
        rc = sc.rule_conflicts(i);
        fprintf('  Rule conflict [%s] %s -> %s (%s)\n', ...
            rc.relation_id, rc.source_symbol, rc.target_symbol, rc.upr_type);
        fprintf('    source allowed <= %.6g, target allowed <= %.6g\n', ...
            rc.source_bound.epsilon, rc.target_bound.epsilon);
        fprintf('    %s\n', rc.message);
    end

    for i = 1:numel(sc.errors)
        err = sc.errors(i);
        fprintf('  Checker error [%s] %s -> %s: %s\n', ...
            err.relation_id, err.source_symbol, err.target_symbol, err.message);
    end
end
