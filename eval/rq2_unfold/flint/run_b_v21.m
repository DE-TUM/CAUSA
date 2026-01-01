function run_b_v21(R)
%RUN_B_V21  After the min/max + operator-rule change (15d4940): PH fixtures,
%   Phase-2 fixture and subject/MSL regression, the affine_declared_over_nonlinear census
%   on v2 and v2.1, and the v2.1 export of the five changed domains. R is the
%   git-ignored results directory; corpus v2.1 is extracted under R/corpus_v21.
%   Each step runs on its own; a failure is reported, the rest continue.
    steps = {
        @() ph_hinge_run(fullfile(R, 'ph_after', 'ph_out.csv'))
        @() run_fixtures(fullfile(R, 'regr'))
        @() run_subjects(fullfile(R, 'regr'))
        @() flag_census(fullfile(R, 'regr', 'flag_census_v2.csv'))
        @() flag_census(fullfile(R, 'regr', 'flag_census_v21.csv'), fullfile(R, 'corpus_v21', 'data'))
        @() v21_export(fullfile(R, 'v21'), fullfile(R, 'corpus_v21', 'data'))
    };
    for i = 1:numel(steps)
        t0 = tic;
        try
            steps{i}(); fprintf('STEP %d ok %.0fs\n', i, toc(t0));
        catch ME
            fprintf('STEP %d FAILED: %s\n', i, getReport(ME, 'basic'));
        end
    end
end
