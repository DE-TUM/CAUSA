function run_list(outDir, tag, paths, ids, labels)
%RUN_LIST  Load each scenario, compute its state, dump everything.
    fcsv = fopen(fullfile(outDir, [tag '_state.csv']), 'w');
    mmscore.runProvenance(fcsv);                     % form-H stamp (docs/PROVENANCE.md, Provenance stamps)
    fprintf(fcsv, 'label,element,kind,D_status,D_lo,D_hi,B_status,B_lo,B_hi,reasons,n_cancelled,n_lambda,detail,band_is_derived\n');
    lpL = fullfile(outDir, [tag '_lp.jsonl']); nlL = fullfile(outDir, [tag '_nl.jsonl']);
    atL = fullfile(outDir, [tag '_attr.jsonl']);
    for f = {lpL, nlL, atL, strrep(atL, '_attr.jsonl', '_attrlp.jsonl')}, stamp_new(f{1}); end
    flog = fopen(fullfile(outDir, [tag '_log.txt']), 'w');
    mmscore.runProvenance(flog);
    for p = 1:numel(paths)
        jp = paths{p};
        raw = jsondecode(fileread(jp)); if iscell(raw), raw = raw{1}; end
        if nargin >= 4 && ~isempty(ids), sid = ids{p}; else, sid = raw(1).scenario_id; end
        if nargin >= 5 && ~isempty(labels), label = labels{p}; else, [~, label] = fileparts(jp); end
        try
            sc = load_mms_scenario(jp, sid);
        catch ME
            fprintf(flog, 'LOAD_REFUSED %s : %s : %s\n', label, ME.identifier, ME.message);
            fprintf(fcsv, '%s,,load_refused,,,,,,,%s,0,0,%s,\n', label, ME.identifier, regexprep(ME.message, '[,\r\n"]', ' '));
            continue;
        end
        t0 = tic;
        try
            S = mmscore.state.compute(sc, struct('export_lp', true));
        catch ME                                    % a refusal by the module (SEMANTICS 12.9)
            if ~strcmp(ME.identifier, 'mmscore:state:twoDesignations'), rethrow(ME); end
            fprintf(flog, 'LOAD_REFUSED %s : %s : %s\n', label, ME.identifier, ME.message);
            fprintf(fcsv, '%s,,load_refused,,,,,,,%s,0,0,%s,\n', label, ME.identifier, ...
                regexprep(ME.message, '[,\r\n"]', ' '));
            continue;
        end
        fprintf(flog, 'OK %s %d elements %.2fs\n', label, numel(S.el), toc(t0));
        state_dump(outDir, label, S, fcsv, lpL, nlL, atL);
    end
    fclose(fcsv); fclose(flog);
end
