function ra_confirm_csv(auditCsv, inputRoot, defrecDir, outCsv)
%RA_CONFIRM_CSV  The confirmation gate (ra_confirm) as a post-pass on an
%   existing audit CSV: no ra_audit call, no LP. Used for the gate on the
%   last valid audit outputs (v2 at 2ccf2a9, mutants at 0cb3619) while the
%   audit at the pin cannot run on v2 (D-1, post-pass).
%   ra_confirm reads only, per rule row: rule_id, group, status, decision,
%   equivalence_class; per rule: its formula and element (ra_load_arch on the
%   SAME input file the audit read); and the definedness record.
%     auditCsv   v2_<reading>.csv (scenario = domain) or mutants_<reading>.csv
%                (scenario = mutant file path relative to inputRoot)
%     inputRoot  the audit/ tree of the commit that produced auditCsv
%     defrecDir  ra_defrec_export output, one <domain>.json
%     outCsv     one row per input row: the identifying and gate-relevant
%                columns copied verbatim, plus confirmation and
%                confirmation_undefined
%   Every rule id in the CSV must be a rule of the loaded input (the gate
%   would otherwise skip a premise silently): error if not.
    o = detectImportOptions(auditCsv, 'Delimiter', ',', 'VariableNamingRule', 'preserve');
    o = setvartype(o, o.VariableNames, 'char');
    T = readtable(auditCsv, o);
    hasCond = ismember('conditional_on_definedness', T.Properties.VariableNames);
    f = fopen(outCsv, 'w');
    if f < 0, error('ruleaudit:io', 'cannot write %s', outCsv); end
    c = onCleanup(@() fclose(f));
    fprintf(f, ['run,scenario,group,element,rule_id,status,decision,equivalence_class,' ...
                'conditional_on_definedness,confirmation,confirmation_undefined\n']);
    [scen, ~, g] = unique(T.scenario, 'stable');
    for s = 1:numel(scen)
        rowsT = T(g == s, :);
        run = rowsT.run{1};
        if startsWith(run, 'v2_')
            in  = fullfile(inputRoot, 'inputs', run, [scen{s} '.json']);
            dom = scen{s};
        else
            in  = fullfile(inputRoot, scen{s});
            [~, nm] = fileparts(scen{s}); dom = extractBefore(nm, '__');
        end
        A = ra_load_arch(jsondecode(fileread(in)));
        ids = {A.rules.id};
        miss = setdiff(rowsT.rule_id, ids);
        if ~isempty(miss)
            error('ruleaudit:gate', '%s: rule ids not in %s: %s', auditCsv, in, strjoin(miss, ' '));
        end
        rules = struct('rule_id', rowsT.rule_id, 'group', rowsT.group, 'status', rowsT.status, ...
                       'decision', rowsT.decision, 'equivalence_class', rowsT.equivalence_class);
        R = ra_confirm(struct('rules', rules), A, jsondecode(fileread(fullfile(defrecDir, [dom '.json']))));
        for i = 1:height(rowsT)
            cond = ''; if hasCond, cond = rowsT.conditional_on_definedness{i}; end
            r = R.rules(i);
            fprintf(f, '%s,%s,"%s",%s,%s,%s,%s,"%s",%s,%s,"%s"\n', run, scen{s}, r.group, ...
                rowsT.element{i}, r.rule_id, r.status, r.decision, r.equivalence_class, cond, ...
                r.confirmation, r.confirmation_undefined);
        end
    end
end
