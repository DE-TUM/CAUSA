function g2_run3(wt, here)
%G2_RUN3  AADL gate G2: only the 8 zero-source tasks (HERE/zero_source_tasks.json), on the commit with both
%   zero-source fixes (planner 483d8cf, harness 10badb4); output results/rq3_score/rerun/aadl_g2/zero_source/.
    cd(wt); run(fullfile(wt, 'startup.m'));
    addpath(here, '-begin');
    out = fullfile(wt, 'results', 'rq3_score', 'rerun', 'aadl_g2', 'zero_source');
    if exist(out, 'dir'), rmdir(out, 's'); end
    mkdir(out);
    t0 = tic;
    g2_batch(fullfile(here, 'zero_source_tasks.json'), out, 'aadl_zero_source', 'fixed');
    fprintf('G2 zero_source ok %.1f s\n', toc(t0));
end
