function p = causa_subject(path)
%CAUSA_SUBJECT  A scenario or fixture path as written in a task file or record of the source repository
%   (relative data/..., eval_fix/.../fixtures/..., or an absolute path into the MSL rule checkout) -> the
%   path under subjects/ of the CAUSA package. Same table as causa_root.py SUBJECTS.
    M = {'data/CPS-MMS-dataset/', 'subjects/corpus/data/CPS-MMS-dataset/'
         'data/DeltaIOT-data/', 'subjects/corpus/data/DeltaIOT-data/'
         'data/CoCoME-data/', 'subjects/cocome/'
         'data/external/uncertaintree/', 'subjects/uncertaintree/'
         'data/fixtures/', 'subjects/fixtures/data/'
         'msl/scenarios_json_v021/', 'subjects/msl/scenarios/'
         'eval_fix/phase3_build/fixtures/', 'subjects/fixtures/rq34/'
         'eval_fix/phase2/fixtures_hinge/', 'subjects/fixtures/rq2_hinge/'
         'eval_fix/phase2/fixtures/', 'subjects/fixtures/rq2/'
         'eval_fix/a6/fixtures/', 'subjects/fixtures/nonlinear/a6/'
         'eval_fix/a8/fixtures/', 'subjects/fixtures/nonlinear/a8/'
         'eval_fix/a9/fixtures/', 'subjects/fixtures/nonlinear/a9/'
         'results/a9/stage1/', 'results/rq4_adjust/data/global_search/tapes_stage1/'
         'subjects/', 'subjects/'};   % already relative to the package root (MSL task files)
    q = strrep(char(path), '\', '/');
    for i = 1:size(M, 1)
        k = strfind(q, M{i, 1});
        if ~isempty(k) && (k(1) == 1 || q(k(1) - 1) == '/')
            rest = q(k(1) + numel(M{i, 1}):end);
            p = fullfile(causa_root(), strrep([M{i, 2} rest], '/', filesep));
            return
        end
    end
    if isfile(path), p = char(path); return; end
    error('causa:subject', 'no subjects/ mapping for %s', path);
end
