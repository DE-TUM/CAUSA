function ra_run_mutants(outDir, defrecDir)
%RA_RUN_MUTANTS  Audit every mutant listed in audit/mutants/index.csv.
%   One CSV per reading: <outDir>/mutants_<reading>.csv, scenario = the
%   mutant file path relative to audit/. Scoring: audit/tools/score_mutants.py.

    here = fileparts(mfilename('fullpath'));
    root = here;   % CAUSA: the mutant set lives in eval/rq1_audit/mutants/mutants
    if nargin < 1 || isempty(outDir), outDir = fullfile(causa_root(), 'results', 'rq1_audit', 'rerun', 'audit_corpus'); end
    if nargin < 2, defrecDir = ''; end   % post-propagation confirmation gate (ra_confirm) when given
    if exist(outDir, 'dir') ~= 7, mkdir(outDir); end
    % audit-v21: index.csv carries a leading '# provenance' line; read a copy without the '#' lines
    lines = splitlines(string(fileread(fullfile(root, 'mutants', 'index.csv'))));
    lines = lines(~startsWith(lines, '#') & strlength(lines) > 0);
    tmp = [tempname '.csv']; writelines(lines, tmp);
    idx = readtable(tmp, 'TextType', 'char', 'Delimiter', ',', 'VariableNamingRule', 'preserve');
    delete(tmp);
    for reading = {'arr', 'ret'}
        sel = find(strcmp(idx.reading, reading{1}));
        results = struct('run', {}, 'scenario', {}, 'R', {});
        for k = sel(:)'
            rel = idx.file{k};
            raw = jsondecode(fileread(fullfile(root, rel)));
            A = ra_load_arch(raw);
            R = ra_audit(A);
            if ~isempty(defrecDir)
                R = ra_confirm(R, A, jsondecode(fileread(fullfile(defrecDir, [idx.domain{k} '.json']))));
            end
            results(end+1) = struct('run', ['mutants_' reading{1}], 'scenario', rel, 'R', R); %#ok<AGROW>
        end
        path = fullfile(outDir, ['mutants_' reading{1} '.csv']);
        ra_write_csv(results, path);
        fprintf('wrote %s (%d mutants)\n', path, numel(results));
    end
end
