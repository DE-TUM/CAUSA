function mq_audit(causaRoot, inDir, outCsv)
%MQ_AUDIT  CAUSA's rule-set audit (ra_load_arch + ra_audit, unchanged) on every audit input in inDir.
    cd(causaRoot); run(fullfile(causaRoot, 'startup.m'));
    files = dir(fullfile(inDir, '*.json'));
    results = struct('run', {}, 'scenario', {}, 'R', {});
    for k = 1:numel(files)
        raw = jsondecode(fileread(fullfile(files(k).folder, files(k).name)));
        A = ra_load_arch(raw);
        R = ra_audit(A);
        results(end+1) = struct('run', 'library', 'scenario', raw.id, 'R', R); %#ok<AGROW>
    end
    ra_write_csv(results, outCsv);
    fprintf('mq_audit: %d systems\n', numel(files));
end
