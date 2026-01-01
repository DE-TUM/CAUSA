function g2_run(wt, here)
%G2_RUN  AADL gate G2: g2_batch (p3_batch without the exhaustive and tighten_all arms) on every subject's violated
%   tasks, with the subject's run config (subjects/aadl/run/<s>.json: tasks, tag, remainderMode); output to
%   results/rq3_score/rerun/aadl_g2/<s>/. Each subject is timed; errors are recorded and the run continues.
    cd(wt); run(fullfile(wt, 'startup.m'));
    addpath(here, '-begin');
    fprintf('CAUSA root %s; g2_batch %s; p3_revise %s\n', causa_root(), which('g2_batch'), which('p3_revise'));
    for s = {'samplework', 'stabilator', 'speed_regulation', 'latency_distributed', 'patterns', 'latency_cs', 'esweek_ex3'}
        C = jsondecode(fileread(fullfile(wt, 'subjects', 'aadl', 'run', [s{1} '.json'])));
        out = fullfile(wt, 'results', 'rq3_score', 'rerun', 'aadl_g2', s{1});
        if ~exist(out, 'dir'), mkdir(out); end
        t0 = tic;
        try
            g2_batch(fullfile(wt, C.tasks), out, C.tag, C.remainderMode);
            fprintf('G2 %s ok %.1f s\n', s{1}, toc(t0));
        catch ME
            fprintf('G2 %s ERROR %s: %s (%.1f s)\n', s{1}, ME.identifier, ME.message, toc(t0));
        end
    end
end
