function g2_run2(wt, here)
%G2_RUN2  AADL gate G2, second pass, on the commit with the zero-source fix:
%   latency_distributed and esweek_ex3 with the filtered task lists (HERE/<s>_tasks_g2.json), and the 8 zero-source
%   tasks set aside (HERE/zero_source_tasks.json, tag aadl_zero_source) -- same harness g2_batch; output to
%   results/rq3_score/rerun/aadl_g2/<name>/ (replacing the failed attempt).
    cd(wt); run(fullfile(wt, 'startup.m'));
    addpath(here, '-begin');
    fprintf('CAUSA root %s\n', causa_root());
    jobs = {'latency_distributed', fullfile(here, 'latency_distributed_tasks_g2.json'), 'aadl_latency_distributed';
            'esweek_ex3', fullfile(here, 'esweek_ex3_tasks_g2.json'), 'aadl_esweek_ex3';
            'zero_source', fullfile(here, 'zero_source_tasks.json'), 'aadl_zero_source'};
    for j = 1:size(jobs, 1)
        out = fullfile(wt, 'results', 'rq3_score', 'rerun', 'aadl_g2', jobs{j, 1});
        if exist(out, 'dir'), rmdir(out, 's'); end
        mkdir(out);
        t0 = tic;
        try
            g2_batch(jobs{j, 2}, out, jobs{j, 3}, 'fixed');
            fprintf('G2 %s ok %.1f s\n', jobs{j, 1}, toc(t0));
        catch ME
            fprintf('G2 %s ERROR %s: %s (%.1f s)\n', jobs{j, 1}, ME.identifier, ME.message, toc(t0));
            for k = 1:numel(ME.stack), fprintf('   at %s line %d\n', ME.stack(k).name, ME.stack(k).line); end
        end
    end
end
