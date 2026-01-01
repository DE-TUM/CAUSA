function a11_msl_partA(mslDir, outDir)
%A11_MSL_PARTA  A11 step 6: Modelica Part A only. The Part A section of eval_msl_v021.m (branch
%   msl-eval, 4dfceb1: eval_fix/msl_eval/eval_msl_v021.m), unchanged, without the Part B revision batch
%   (p3_batch). Writes OUTDIR/msl_states.csv, starting with the mmscore.runProvenance line; graded by
%   grade_msl_v021.py (copied unchanged from 4dfceb1). Run with the analysis code at tag
%   icsa2027-eval-a9 on the path (mmscore.repoRoot = that checkout), so the stamp names that commit.
    if ~exist(outDir, 'dir'), mkdir(outDir); end
    sound = readtable(fullfile(mslDir, 'rq3_spec', 'rq3_soundness.csv'), 'TextType', 'char', 'Delimiter', ',');
    sound = sound(lower(string(sound.in_strict_set)) == "true", :);
    assert(height(sound) == 74, 'expected 74 strict elements, found %d', height(sound));
    rules = readtable(fullfile(mslDir, 'rq3_spec', 'rules_v021.csv'), 'TextType', 'char', 'Delimiter', ',');
    need = [cellstr(sound.folder), cellstr(sound.element_id); cellstr(rules.system), cellstr(rules.quantity)];
    [~, ia] = unique(strcat(need(:, 1), '|', need(:, 2)), 'stable'); need = need(ia, :);
    systems = unique(need(:, 1), 'stable');

    f = fopen(fullfile(outDir, 'msl_states.csv'), 'w'); mmscore.runProvenance(f);
    fprintf(f, 'system,symbol,D_status,D_lo,D_hi,r_e,a_lambda,sources,a,attr_status\n');
    for s = 1:numel(systems)
        js = fullfile(mslDir, 'scenarios', [systems{s} '_mms.json']);   % CAUSA: subjects/msl/scenarios
        raw = jsondecode(fileread(js)); if iscell(raw), raw = raw{1}; end; sid = raw(1).scenario_id;
        S = mmscore.state.compute(load_mms_scenario(js, sid));
        for k = find(strcmp(need(:, 1), systems{s}))'
            sym = need{k, 2}; st = mmscore.state.of(S, sym);
            lo = NaN; hi = NaN; re = 'undefined'; al = ''; srcs = ''; a = ''; ast = 'ok';
            if strcmp(st.D_status, 'ok'), lo = st.D(1); hi = st.D(2); re = sprintf('%.17g', mmscore.state.hw(st, 'D')); end
            try
                A = mmscore.state.attribution(S, sym, false);
                al = sprintf('%.17g', A.a_lambda); srcs = strjoin(A.sources, ';'); a = strjoin(arrayfun(@(v) sprintf('%.17g', v), A.a, 'UniformOutput', false), ';');
            catch ME
                ast = ME.identifier;
            end
            fprintf(f, '%s,%s,%s,%.17g,%.17g,%s,%s,%s,%s,%s\n', systems{s}, sym, st.D_status, lo, hi, re, al, srcs, a, ast);
        end
        fprintf('MSL %s: %d elements\n', systems{s}, sum(strcmp(need(:, 1), systems{s})));
    end
    fclose(f);
end
