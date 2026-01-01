function ra_run_v2(outDir, defrecDir)
%RA_RUN_V2  Audit the declared v2 rule sets, once per reading (arr, ret).
%   Inputs: audit/inputs/v2_<reading>/*.json (audit/tools/v2_to_audit.py).
%   Output: <outDir>/v2_arr.csv and <outDir>/v2_ret.csv, one row per rule.

    here = fileparts(mfilename('fullpath'));
    root = causa_root();
    if nargin < 1 || isempty(outDir), outDir = fullfile(root, 'results', 'rq1_audit', 'rerun', 'audit_corpus'); end
    if nargin < 2, defrecDir = ''; end   % post-propagation confirmation gate (ra_confirm) when given
    if exist(outDir, 'dir') ~= 7, mkdir(outDir); end
    for reading = {'arr', 'ret'}
        files = dir(fullfile(root, 'subjects', 'corpus', 'audit_inputs', ['v2_' reading{1}], '*.json'));
        results = struct('run', {}, 'scenario', {}, 'R', {});
        for k = 1:numel(files)
            raw = jsondecode(fileread(fullfile(files(k).folder, files(k).name)));
            A = ra_load_arch(raw);
            R = ra_audit(A);
            [~, dom] = fileparts(files(k).name);
            if ~isempty(defrecDir)
                R = ra_confirm(R, A, jsondecode(fileread(fullfile(defrecDir, [dom '.json']))));
            end
            results(end+1) = struct('run', ['v2_' reading{1}], 'scenario', dom, 'R', R); %#ok<AGROW>
        end
        path = fullfile(outDir, ['v2_' reading{1} '.csv']);
        ra_write_csv(results, path);
        fprintf('wrote %s (%d scenarios)\n', path, numel(results));
    end
end
