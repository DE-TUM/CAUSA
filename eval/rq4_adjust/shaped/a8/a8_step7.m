function a8_step7(outDir, mslTasks)
%A8_STEP7  Amendment A8, step 7 (docs/amendments/A8.md): one export per rule (p3_info, with the
%   A8 input blocks) for R-WIND-1, CoCoME RT and the 62 MSL rules, planned in shaped, scaled and
%   fixed mode (p3_plan.py; scaled and fixed must equal A6's step-6 plans), and one
%   re-propagation per decided shaped revision at the returned k for r'. No strategy is rerun.
%   Writes OUT_DIR/step7_info.jsonl, step7_tasks.json, step7_plan_{shaped,scaled,fixed}.json,
%   step7_rprime.jsonl (jsonl files start with mmscore.runProvenance).
    R = mmscore.repoRoot();
    here = fullfile(causa_root(), 'approach', 'adjust');   % CAUSA: p3_plan.py; tasks in eval/common/harness/tasks_original
    addpath(fullfile(causa_root(), 'eval', 'common', 'harness'));
    if ~exist(outDir, 'dir'), mkdir(outDir); end
    T = {};
    T = [T, pick(fullfile(causa_root(), 'eval', 'common', 'harness', 'tasks_original', 'v21.json'), {'v21/wind_turbine/R-WIND-1'})];
    T = [T, pick(fullfile(causa_root(), 'eval', 'common', 'harness', 'tasks_original', 'cocome_RT.json'), {'cocome/RT'})];
    M = jsondecode(fileread(mslTasks)); if isstruct(M), M = num2cell(M); end
    assert(numel(M) == 62, 'expected 62 MSL tasks, found %d', numel(M));
    T = [T, M(:)'];
    infoF = fullfile(outDir, 'step7_info.jsonl'); tasksF = fullfile(outDir, 'step7_tasks.json');
    f = fopen(infoF, 'w'); mmscore.runProvenance(f); fclose(f);
    for i = 1:numel(T)
        t = T{i};
        app(infoF, p3_info(load_mms_scenario(file_of(R, t), t.sid), t));
    end
    f = fopen(tasksF, 'w'); fprintf(f, '%s', jsonencode(T)); fclose(f);
    plans = struct();
    for mode = {'shaped', 'scaled', 'fixed'}
        pf = fullfile(outDir, ['step7_plan_' mode{1} '.json']);
        [st, msg] = system(sprintf('python "%s" "%s" "%s" "%s" %s', fullfile(here, 'p3_plan.py'), infoF, pf, tasksF, mode{1}));
        fprintf('%s', msg);
        if st ~= 0, error('a8:plan', 'p3_plan.py (%s) failed', mode{1}); end
        P = jsondecode(fileread(pf)); P = P.tasks; if isstruct(P), P = num2cell(P); end
        plans.(mode{1}) = P;
    end
    rf = fullfile(outDir, 'step7_rprime.jsonl');
    f = fopen(rf, 'w'); mmscore.runProvenance(f); fclose(f);
    P = plans.shaped;
    for i = 1:numel(T)
        t = T{i}; p = P{i}; assert(strcmp(p.id, t.id));
        cj = p.causa_joint;
        if ~strcmp(cj.status, 'ok'), continue; end
        Re = cellstr(p.R_e(:)'); fn = fieldnames(cj.k);
        names = cellfun(@(n) unmangle(n, Re), fn, 'UniformOutput', false)';
        kv = cellfun(@(n) cj.k.(n), fn)';
        if strcmp(t.kind, 'mag'), b = t.eps; else, b = t.limit; end
        v = p3_measure(p3_revise(load_mms_scenario(file_of(R, t), t.sid), names, kv), t.element, t.kind);
        app(rf, struct('task', t.id, 'k', cj.k, 'r_prime', v, 'bound', b, 'meets', v <= b));
    end
    fprintf('A8 step 7: %d tasks planned, revisions re-propagated\n', numel(T));
end

function file = file_of(R, t)
    file = causa_subject(t.file);
end

function T = pick(file, ids)
    A = jsondecode(fileread(file)); if isstruct(A), A = num2cell(A); end
    T = {};
    for i = 1:numel(ids)
        j = find(cellfun(@(t) strcmp(t.id, ids{i}), A), 1);
        assert(~isempty(j), 'a8: task %s not in %s', ids{i}, file);
        T{end+1} = A{j}; %#ok<AGROW>
    end
end

function n = unmangle(field, R)
    j = find(strcmp(cellfun(@matlab.lang.makeValidName, R, 'UniformOutput', false), field), 1);
    n = R{j};
end

function app(fn, rec)
    f = fopen(fn, 'a'); fprintf(f, '%s\n', jsonencode(rec, 'ConvertInfAndNaN', true)); fclose(f);
end
