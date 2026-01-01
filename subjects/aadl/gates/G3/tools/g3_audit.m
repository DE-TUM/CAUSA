function g3_audit(wt, mode, outDir)
%G3_AUDIT  AADL gate G3 (subjects/aadl/GATES.md), MATLAB part, CAUSA ra_audit (f4085aa) in the worktree WT.
%   mode 'base': audit every subjects/aadl/*/audit/*.json (clean inputs, mag arr rules) -> OUTDIR/base.csv
%                (scenario = input file stem; the generator's baseline and the clean controls)
%   mode 'mut' : audit every mutant listed in OUTDIR/index.csv -> OUTDIR/mutants.csv (scenario = index 'file')
    cd(wt); run(fullfile(wt, 'startup.m'));
    addpath(fullfile(wt, 'approach', 'audit'));
    fprintf('ra_audit: %s\n', which('ra_audit'));
    results = struct('run', {}, 'scenario', {}, 'R', {});
    switch mode
        case 'base'
            files = dir(fullfile(wt, 'subjects', 'aadl', '*', 'audit', '*.json'));
            for k = 1:numel(files)
                raw = jsondecode(fileread(fullfile(files(k).folder, files(k).name)));
                [~, stem] = fileparts(files(k).name);
                results(end+1) = struct('run', 'aadl_base', 'scenario', stem, 'R', ra_audit(ra_load_arch(raw))); %#ok<AGROW>
            end
            ra_write_csv(results, fullfile(outDir, 'base.csv'));
        case 'mut'
            L = splitlines(strtrim(fileread(fullfile(outDir, 'index.csv'))));
            L = L(~startsWith(L, '#'));
            for i = 2:numel(L)
                c = strsplit(L{i}, ',');
                raw = jsondecode(fileread(fullfile(outDir, c{1})));
                results(end+1) = struct('run', 'aadl_mut', 'scenario', c{1}, 'R', ra_audit(ra_load_arch(raw))); %#ok<AGROW>
            end
            ra_write_csv(results, fullfile(outDir, 'mutants.csv'));
    end
    fprintf('g3_audit %s: %d inputs\n', mode, numel(results));
end
