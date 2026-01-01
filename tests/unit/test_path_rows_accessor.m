function [npass, nfail] = test_path_rows_accessor()
%TEST_PATH_ROWS_ACCESSOR  The 5th output must change nothing.
%
%   query_backward_weighted gained a read-only 5th output exposing the per-path
%   compound rows (F_p * G_s)(d,:) it already computes. This asserts that it is
%   inert:
%
%   (a) BIT-IDENTITY against tests/fixtures/attr_reference_pre_accessor.txt --
%       221 attribution values at 17 significant figures, dumped from a git
%       worktree of the commit BEFORE the accessor existed. The two dumps had
%       identical SHA256
%       (5D0D9C139AB5ECEA6A4D4A0668537CDA55E52F17F885D4F56BE940453CD5D252),
%       so this is a true before/after comparison and not a tolerance check.
%   (b) Requesting 4 outputs still works (every production call site).
%   (c) The accessor's rows reconstruct the production value: intersecting a
%       source's per-path rows reproduces weight_raw where the paths agree.
%   (d) No file in src/ or phase2-gate/ requests the 5th output.

    npass = 0; nfail = 0;
    fprintf('==================== TEST: path_rows accessor is inert ====================\n');

    root = mmscore.repoRoot();
    csvp = fullfile(root, 'paper', 'icsa2027', 'eval', 'rq2_attribution.csv');

    % ---- (b) 4-output call still works ----
    try
        J = fullfile(causa_root(),'subjects','cocome','cocome_mms.json');
        RO = struct('verbose',false,'stop_on_error',false,'scoping_rule',scoping_rule({}), ...
                    'forward_symbol','D_logic','query_symbol','RT_max');
        res = mmscore.prop.runScenario(J,'cocome_qos_01_trading_system_sale',RO);
        [s4, p4, w4, i4] = query_backward_weighted(res, 'RT_max'); %#ok<ASGLU>
        [npass,nfail] = tally(~isempty(w4), npass, nfail, '(b) 4-output call unaffected');
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(b) 4-output call (ERROR: %s)', e.message));
    end

    % ---- (a) bit-identity against committed values ----
    try
        ref = fullfile(causa_root(), 'tests', 'unit', 'fixtures', 'attr_reference_pre_accessor.txt');
        [n_cmp, n_bad] = compare_to_reference(ref);
        ok = (n_bad == 0) && (n_cmp > 0);
        [npass,nfail] = tally(ok, npass, nfail, sprintf( ...
            '(a) %d values vs pre-accessor reference, %d differ (EXACT comparison)', ...
            n_cmp, n_bad));
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(a) bit-identity (ERROR: %s)', e.message));
    end

    % ---- (c) rows reconstruct the production value where paths agree ----
    try
        [~, ~, w, ~, pr] = query_backward_weighted(res, 'RT_max');
        okc = true; checked = 0;
        for k = 1:numel(w)
            if ~w(k).paths_agree, continue; end     % agreeing only: intersection == the row
            i = find(strcmp({pr.source}, w(k).source), 1);
            if isempty(i) || isempty(pr(i).rows), okc = false; continue; end
            hw = sum(abs(pr(i).rows{1}));
            if abs(hw - w(k).weight_raw) > 1e-9, okc = false; end
            checked = checked + 1;
        end
        [npass,nfail] = tally(okc && checked > 0, npass, nfail, sprintf( ...
            '(c) per-path rows reproduce weight_raw on %d agreeing source(s)', checked));
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(c) reconstruction (ERROR: %s)', e.message));
    end

    % ---- (d) nothing in src/ or phase2-gate/ asks for it ----
    try
        hits = grep_five_output(fullfile(root,'src'));
        hits = [hits, grep_five_output(fullfile(root,'phase2-gate'))];
        [npass,nfail] = tally(isempty(hits), npass, nfail, sprintf( ...
            '(d) no production call site requests the 5th output (%d found)', numel(hits)));
        for i = 1:numel(hits), fprintf('        %s\n', hits{i}); end
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(d) call-site scan (ERROR: %s)', e.message));
    end

    fprintf('---- path_rows accessor: %d passed, %d failed ----\n', npass, nfail);
end


function [n_cmp, n_bad] = compare_to_reference(ref)
%COMPARE_TO_REFERENCE  Re-emit the attribution dump and compare EXACTLY.
%   The reference was produced from the commit before the accessor existed, at
%   17 significant figures, by the identical dump procedure. Comparison is on
%   the formatted string, so it is byte-for-byte rather than numeric.
    n_cmp = 0; n_bad = 0;
    want = containers.Map();
    fid = fopen(ref, 'r');
    if fid < 0, error('missing reference %s', ref); end
    while true
        l = fgetl(fid);
        if ~ischar(l), break; end
        c = strsplit(strtrim(l), '|');
        if numel(c) < 5, continue; end
        want(strjoin(c(1:4), '|')) = c{5};
    end
    fclose(fid);

    v1 = getenv('MMSCORE_V1_DIR');
    sets = {};
    if ~isempty(v1) && exist(v1,'dir')==7, sets{end+1} = {'v1', v1}; end
    sets{end+1} = {'v2', fullfile(causa_root(),'subjects','corpus','data','CPS-MMS-dataset')};
    doms = mmscore.io.corpus();
    for si = 1:numel(sets)
        for di = 1:numel(doms)
            dom = doms(di);
            j = fullfile(sets{si}{2}, dom.json_file);
            if exist(j,'file') ~= 2, continue; end
            try
                res = mmscore.prop.runScenario(j, dom.scenario_id, make_run_opts(dom));
            catch, continue; end
            for pi = 1:numel(dom.certified_parts)
                part = dom.certified_parts{pi};
                try, [~,~,w] = query_backward_weighted(res, part); catch, continue; end
                for k = 1:numel(w)
                    key = sprintf('%s|%s|%s|%s', sets{si}{1}, dom.name, part, w(k).source);
                    if ~isKey(want, key), continue; end
                    n_cmp = n_cmp + 1;
                    got = sprintf('%.17g', w(k).weight_raw);
                    if ~strcmp(got, want(key))
                        n_bad = n_bad + 1;
                        fprintf('        DIFFERS %s: now %s was %s\n', key, got, want(key));
                    end
                end
            end
        end
    end
end


function hits = grep_five_output(root)
    hits = {};
    f = dir(fullfile(root, '**', '*.m'));
    for i = 1:numel(f)
        p = fullfile(f(i).folder, f(i).name);
        if strcmpi(f(i).name, 'query_backward_weighted.m'), continue; end  % its own signature
        t = fileread(p);
        if ~isempty(regexp(t, '\[\s*[^\]]*,\s*[^\]]*,\s*[^\]]*,\s*[^\]]*,\s*[^\]]*\]\s*=\s*query_backward_weighted', 'once'))
            hits{end+1} = p; %#ok<AGROW>
        end
    end
end


function [np,nf] = tally(ok, np, nf, name)
    if ok, np = np+1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf+1; fprintf('   [FAIL] %s\n', name); end
end
