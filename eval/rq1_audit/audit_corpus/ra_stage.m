function ra_stage(stage, outDir, defrecDir, dumpMat, dumpRef)
%RA_STAGE  One stamped MATLAB stage of the audit-v21 runs.
%   The stage first writes its own stamp (mmscore.runProvenance) and refuses a DIRTY working tree or a core pin
%   mismatch, so the stamp names committed inputs. Every text output of the stage (.csv, .txt in outDir, written
%   during the stage) gets that line prepended; every defrec JSON gets a top-level "provenance".
%     ra_stage('defrec', '', defrecDir, dumpMat, dumpRef)  ra_defrec_export(dumpMat, defrecDir); exactly 11 domains;
%                                                          records dumpRef (repo path @ commit), the dump's sha256
%                                                          and the dump's own provenance variable
%     ra_stage('v2', outDir, defrecDir)                    ra_run_fixtures(outDir) (every fixture must match),
%                                                          then ra_run_v2(outDir, defrecDir)
%     ra_stage('mutants', outDir, defrecDir)               ra_run_mutants(outDir, defrecDir)
    tmp = [tempname '.stamp'];
    f = fopen(tmp, 'w'); p = mmscore.runProvenance(f); fclose(f);
    line = strtrim(fileread(tmp)); delete(tmp);
    fprintf('%s\n', line);
    assert(p.pin_ok, 'ra_stage:pin', 'core pin mismatch: refused');
    assert(~p.analysis_dirty, 'ra_stage:dirty', 'DIRTY WORKING TREE: refused');
    t0 = datetime('now') - seconds(2);
    switch stage
        case 'defrec'
            ra_defrec_export(dumpMat, defrecDir);
            files = dir(fullfile(defrecDir, '*.json'));
            assert(numel(files) == 11, 'ra_stage:defrec', 'expected 11 v2 domains, exported %d', numel(files));
            md = java.security.MessageDigest.getInstance('SHA-256');
            fid = fopen(dumpMat, 'r'); bytes = fread(fid, inf, '*uint8'); fclose(fid);
            sha = lower(reshape(dec2hex(typecast(md.digest(bytes), 'uint8'))', 1, []));
            dp = '';
            w = whos('-file', dumpMat);
            if any(strcmp({w.name}, 'provenance')), S = load(dumpMat, 'provenance'); dp = char(S.provenance); end
            head = sprintf('"provenance":%s,"source_dump_ref":%s,"source_dump_sha256":"%s","source_dump_provenance":%s,', ...
                           jsonencode(line), jsonencode(dumpRef), sha, jsonencode(dp));
            for k = 1:numel(files)
                fn = fullfile(files(k).folder, files(k).name);
                txt = fileread(fn);
                assert(txt(1) == '{', 'ra_stage:defrec', 'unexpected JSON start in %s', fn);
                fid = fopen(fn, 'w'); fwrite(fid, ['{' head txt(2:end)]); fclose(fid);
            end
            return
        case 'v2'
            nM = ra_run_fixtures(outDir);
            assert(nM == 0, 'ra_stage:fixtures', '%d fixture mismatch(es): v2 not run', nM);
            ra_run_v2(outDir, defrecDir);
        case 'mutants'
            ra_run_mutants(outDir, defrecDir);
        otherwise
            error('ra_stage:stage', 'unknown stage %s', stage);
    end
    outs = [dir(fullfile(outDir, '*.csv')); dir(fullfile(outDir, '*.txt'))];
    for k = 1:numel(outs)
        if datetime(outs(k).datenum, 'ConvertFrom', 'datenum') < t0, continue; end
        fn = fullfile(outs(k).folder, outs(k).name);
        txt = fileread(fn);
        fid = fopen(fn, 'w'); fwrite(fid, [line newline txt]); fclose(fid);
        fprintf('stamped %s\n', fn);
    end
end
