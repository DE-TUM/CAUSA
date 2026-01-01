function ra_write_csv(results, path)
%RA_WRITE_CSV  One CSV per run: one row per rule.
%   results: struct array with fields run, scenario, R (from RA_AUDIT).
%   A row whose rule uses the retained reading carries the stated assumption
%   that the reading is defined (L_e intersect D_e non-empty), which cannot be
%   decided before propagation.

    f = fopen(path, 'w');
    if f < 0, error('ruleaudit:io', 'cannot write %s', path); end
    c = onCleanup(@() fclose(f));
    fprintf(f, ['run,scenario,group,element,rule_id,status,reasons,decision,' ...
                'group_contradiction,minimal_unsat_subsets,equivalence_class,' ...
                'near_boundary,dnf_size_all_rules,dnf_size_max_query,n_lp,runtime_s,' ...
                'assumption,corpus_issue,note,conditional_on_definedness,undecided_subsets,flags']);
    % post-propagation confirmation gate (ra_confirm), when it was applied
    gate = numel(results) > 0 && isfield(results(1).R.rules, 'confirmation');
    if gate, fprintf(f, ',confirmation,confirmation_undefined'); end
    fprintf(f, '\n');
    for k = 1:numel(results)
        rows = results(k).R.rules;
        for i = 1:numel(rows)
            r = rows(i);
            asm = '';
            if r.uses_ret && strcmp(r.status, 'defined')
                asm = 'retained reading assumed defined (L_e and D_e intersect)';
            end
            gc = '';
            if strcmp(r.status, 'defined'), gc = r.group_contradiction; end
            fprintf(f, '%s,%s,"%s",%s,%s,%s,"%s",%s,%s,"%s","%s",%d,%s,%s,%d,%s,"%s",%d,"%s",%d,"%s","%s"', ...
                results(k).run, results(k).scenario, r.group, r.element, r.rule_id, ...
                r.status, r.reasons, r.decision, gc, r.mus, r.equivalence_class, ...
                r.near_boundary, num(r.dnf_all), num(r.dnf_max), r.n_lp, num(r.runtime_s), ...
                asm, r.corpus_issue, r.note, r.conditional, r.undecided_subsets, r.flags);
            if gate, fprintf(f, ',%s,"%s"', r.confirmation, r.confirmation_undefined); end
            fprintf(f, '\n');
        end
    end
end

function s = num(x)
    if isnan(x), s = ''; else, s = sprintf('%.6g', x); end
end
