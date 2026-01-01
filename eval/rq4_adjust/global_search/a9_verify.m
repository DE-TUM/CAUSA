function a9_verify(outFile, tasksFile, incFile)
%A9_VERIFY  Amendment A9, Stage 3: one module re-propagation at every final exact-mode incumbent
%   (incumbents.json from a9_stage3_run.py), compared with the replay value. TASKSFILE: the
%   Stage-1 task list (incumbent n = position). Writes OUTFILE (first line: runProvenance):
%   task, r_prime, replay_value, equal (bitwise), eps, meets.
    R = mmscore.repoRoot();
    addpath(fullfile(causa_root(), 'eval', 'common', 'harness'));   % CAUSA (approach/adjust is on the path)
    T = jsondecode(fileread(tasksFile)); if isstruct(T), T = num2cell(T); end
    I = jsondecode(fileread(incFile)); if isstruct(I), I = num2cell(I); end
    f = fopen(outFile, 'w'); mmscore.runProvenance(f);
    fprintf(f, 'task,r_prime,replay_value,equal,eps,meets\n');
    for i = 1:numel(I)
        x = I{i}; t = T{x.n};
        file = causa_subject(t.file);
        sc = load_mms_scenario(file, t.sid);
        nm = fieldnames(x.k); kv = cellfun(@(n) x.k.(n), nm)';
        v = p3_measure(p3_revise(sc, nm(:)', kv), t.element, t.kind);
        fprintf(f, '%s,%.17g,%.17g,%d,%.17g,%d\n', x.task, v, x.replay_value, v == x.replay_value, x.eps, v <= x.eps);
    end
    fclose(f);
end
