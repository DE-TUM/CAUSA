function a6_lemma_check(outDir, mslTasks, nDraw, seed)
%A6_LEMMA_CHECK  Amendment A6, step 1 (docs/amendments/A6.md), with the padding constant of the
%   user decision of 2026-10-08:  c_r(1) = tau M_r(1) + 2 oiv_r(1)  (never below factor - w).
%   Lemma checked:  a_e(lambda_r)(k) <= t_r w_r(1) + c_r(1),  t_r = max k_s over the sources
%   upstream of r. w_r(1), c_r(1) are the contributions to e of the two parts of relation r's
%   remainder column at k = 1 (|g_lambda_r| in the ratio w : c to its factor); a_e(lambda_r)(k)
%   is |g| of the column after renewed propagation (Xi_e separable: no row touches it).
%   Per subject and draw:
%     (a) a_e(lambda_r)(k) / (t_r w_r(1) + c_r(1)) <= 1 + 1e-9        STOP if violated
%     (b) oiv_r(k) <= 2 oiv_r(1)                                      STOP if violated
%     (c) M_r(k) <= M_r(1)                                            STOP if violated
%     (d) the largest ratio of any intermediate value's magnitude in the min/max error term at
%         k over its magnitude at k = 1 (a6_trackiv; operations paired by position)   reported
%   Also reported, not graded: renewed r'(k) against the scaled prediction r_hat(k, t) on the
%   k = 1 system.
%   Subjects: R-WIND-1, CoCoME RT, fixtures Q05 and L03, and 10 MSL rules (MSLTASKS, the MSL
%   Part B task file; two per ruled system, fixed below). NDRAW random k in [0, 1]^|S| per
%   subject (default 50; rng SEED, default 20261008), S = the sources reaching e and every
%   source upstream of a remainder. Writes OUT_DIR/a6_lemma_rows.csv (one row per subject,
%   draw, relation) and a6_lemma_summary.csv (one per subject), each starting with the
%   mmscore.runProvenance line.
    if nargin < 3, nDraw = 50; end
    if nargin < 4, seed = 20261008; end
    R = mmscore.repoRoot();
    addpath(fullfile(causa_root(), 'eval', 'common', 'harness'));   % CAUSA (approach/adjust is on the path)
    if ~exist(outDir, 'dir'), mkdir(outDir); end
    T = {};
    T = [T, pick(fullfile(causa_root(), 'eval', 'common', 'harness', 'tasks_original', 'v21.json'), {'v21/wind_turbine/R-WIND-1'}, 'R-WIND-1')];
    T = [T, pick(fullfile(causa_root(), 'eval', 'common', 'harness', 'tasks_original', 'cocome_RT.json'), {'cocome/RT'}, 'CoCoME RT')];
    T = [T, pick(fullfile(causa_root(), 'subjects', 'fixtures', 'rq34', 'tasks_fixtures.json'), {'Q05_nonlinear_readback'}, 'fixture Q05')];
    T = [T, pick(fullfile(causa_root(), 'subjects', 'fixtures', 'nonlinear', 'a6', 'tasks_a6_fixtures.json'), {'L03_square'}, 'fixture L03')];
    msl = {'R-MSL-DCPM_CurrentControlled-Ta-eps1', 'R-MSL-DCPM_CurrentControlled-k-eps10', ...
           'R-MSL-Polyphase_TestSensors-P-eps1', 'R-MSL-Polyphase_TestSensors-IRMS-eps10', ...
           'R-MSL-QuasiStatic_Polyphase_TestSensors-Q-eps2', 'R-MSL-QuasiStatic_Polyphase_TestSensors-S-eps5', ...
           'R-MSL-SignalGenerator-C-std', 'R-MSL-SignalGenerator-R2-eps1', ...
           'R-MSL-Vehicle-fDrag-eps5', 'R-MSL-Vehicle-gain__k-eps1'};
    T = [T, pick(mslTasks, msl, 'MSL')];

    fr = fopen(fullfile(outDir, 'a6_lemma_rows.csv'), 'w'); mmscore.runProvenance(fr);
    fprintf(fr, ['subject,task,draw,relation,t_r,a_lambda_k,w1,c1,bound,ratio_a,a_ok,oiv1,oivk,b_ok,M1,Mk,c_ok,' ...
                 'mag_ratio_d,n_ops_d,r_prime,r_hat_scaled,pred_ratio,status\n']);
    fs = fopen(fullfile(outDir, 'a6_lemma_summary.csv'), 'w'); mmscore.runProvenance(fs);
    fprintf(fs, ['subject,task,separable,n_relations,n_no_split,n_sources,n_draws,n_undefined,worst_ratio_a,stop_a,' ...
                 'viol_b,max_oivk_over_oiv1,viol_c,max_mag_ratio_d,padding_share_of_a_lambda,worst_pred_ratio,note\n']);
    fprintf(fs, 'fixture L01,L01,n/a,0,0,0,0,0,,,,,,,,,"synthetic record (no relation): nothing to re-propagate; graded in test_a6_units.py"\n');
    rng(seed);
    for i = 1:numel(T)
        tk = T{i};
        file = causa_subject(tk.file);
        sc = load_mms_scenario(file, tk.sid);
        S1 = mmscore.state.compute(sc);
        [sys1, et1, tgt] = sysof(S1, tk.element);
        own = sys1.owner; used = find(sys1.g ~= 0 | any(sys1.R ~= 0, 1));
        isLam = startsWith(own, 'lambda:');
        sep = separable(sys1, used);
        lam = used(isLam(used)); nNS = 0;
        rel = struct('owner', {}, 'key', {}, 'up', {}, 'w1', {}, 'c1', {}, 'M1', {}, 'oiv1', {}, 'mag1', {});
        for j = lam
            key = own{j}(numel('lambda:') + 1:end);
            tm = et1.lambda(strcmp({et1.lambda.eq_key}, key));
            if ~all(isfinite(tm.rem_nearest)), nNS = nNS + 1; continue; end   % no split: A6 keeps it fixed
            wr = (tm.rem_nearest(2) - tm.rem_nearest(1)) / 2;
            cr = max(tm.tau * Mof(tm) + 2 * oivof(tm), tm.factor - wr);         % c_r(1), decision 2026-10-08
            g1 = abs(sys1.g(j));
            rel(end+1) = struct('owner', own{j}, 'key', key, 'up', {upstream(S1, tm)}, ...
                'w1', g1 * wr / tm.factor, 'c1', g1 * cr / tm.factor, 'M1', Mof(tm), 'oiv1', oivof(tm), ...
                'mag1', {mags(tm)}); %#ok<AGROW>
        end
        srcs = unique([own(used(~isLam(used) & ~cellfun(@isempty, own(used)))), rel.up], 'sorted');
        worst = 0; nB = 0; nC = 0; nU = 0; wp = 0; mo = 0; md = NaN;
        cs = 0; as = 0;
        for r = rel, cs = cs + r.c1; as = as + r.w1 + r.c1; end
        share = cs / as;
        for d = 1:nDraw
            k = rand(1, numel(srcs));
            try
                Sk = mmscore.state.compute(p3_revise(sc, srcs, k));
                [sysk, etk] = sysof(Sk, tk.element);
                rp = mmscore.state.hw(mmscore.state.of(Sk, tgt), 'D');
            catch ME
                nU = nU + 1;
                fprintf(fr, '%s,%s,%d,,,,,,,,,,,,,,,,,,,,"undefined: %s"\n', tk.label, tk.id, d, strrep(ME.message, '"', ''));
                continue;
            end
            % scaled prediction on the k = 1 system: sources by k_s, w parts by t_r, c parts fixed
            gs = sys1.g;
            for j = used(~isLam(used))
                q = find(strcmp(srcs, own{j}), 1); if ~isempty(q), gs(j) = gs(j) * k(q); end
            end
            for r = rel
                tr = max([0, k(ismember(srcs, r.up))]);
                j = find(strcmp(own, r.owner), 1);
                gs(j) = sign(sys1.g(j)) * (tr * r.w1 + r.c1);
            end
            [lo, hi] = mmscore.state.xiRange(gs, 0, sys1.R, sys1.rhs, false);
            rh = (hi - lo) / 2; pr = rp / rh; wp = max(wp, pr);
            for r = rel
                tr = max([0, k(ismember(srcs, r.up))]);
                jk = find(strcmp(sysk.owner, r.owner), 1);
                ak = 0; if ~isempty(jk), ak = abs(sysk.g(jk)); end
                tmk = etk.lambda(strcmp({etk.lambda.eq_key}, r.key));
                Mk = Mof(tmk); ok_C = Mk <= r.M1;
                ok_B = oivof(tmk) <= 2 * r.oiv1;
                mk = mags(tmk); rd = NaN; nop = numel(mk);
                if ~isempty(mk) && numel(mk) == numel(r.mag1)
                    z = r.mag1 > 0; rd = max(mk(z) ./ r.mag1(z));
                    if any(~z & mk > 0), rd = Inf; end
                elseif ~isempty(mk)
                    rd = NaN;                                   % operation counts differ: not paired
                end
                if ~isnan(rd), md = max([md, rd]); end
                b = tr * r.w1 + r.c1; ratio = ak / b; ok_A = ratio <= 1 + 1e-9;
                worst = max(worst, ratio); nB = nB + ~ok_B; nC = nC + ~ok_C;
                if r.oiv1 > 0, mo = max(mo, oivof(tmk) / r.oiv1); end
                fprintf(fr, '%s,%s,%d,"%s",%.17g,%.17g,%.17g,%.17g,%.17g,%.17g,%d,%.17g,%.17g,%d,%.17g,%.17g,%d,%.17g,%d,%.17g,%.17g,%.17g,ok\n', ...
                    tk.label, tk.id, d, r.key, tr, ak, r.w1, r.c1, b, ratio, ok_A, r.oiv1, oivof(tmk), ok_B, ...
                    r.M1, Mk, ok_C, rd, nop, rp, rh, pr);
            end
        end
        fprintf(fs, '%s,%s,%d,%d,%d,%d,%d,%d,%.17g,%d,%d,%.17g,%d,%.17g,%.17g,%.17g,""\n', tk.label, tk.id, sep, ...
            numel(rel), nNS, numel(srcs), nDraw, nU, worst, worst > 1 + 1e-9, nB, mo, nC, md, share, wp);
        fprintf('A6 step 1: %s %s worst_a %.12g viol_b %d viol_c %d undefined %d mag_d %.6g share %.3g pred %.6g\n', ...
            tk.label, tk.id, worst, nB, nC, nU, md, share, wp);
    end
    fclose(fr); fclose(fs);
end

function m = mags(tm)
%MAGS  (d): the magnitudes of every intermediate value of the min/max error term, in order.
    m = [];
    if isempty(tm.err_expr), return; end
    global A6_TRACK %#ok<GVMIS>
    A6_TRACK = [];
    box = struct();
    for j = 1:size(tm.hull, 1), box.(sprintf('zzin%dzz', j)) = a6_trackiv(tm.hull(j, 1), tm.hull(j, 2)); end
    evalbox(strrep(tm.err_expr, 'mmscore.state.oiv.lit', 'a6_trackiv.lit'), box);
    m = A6_TRACK;
end

function a6__v = evalbox(a6__s, a6__box)
    a6__n = fieldnames(a6__box);
    for a6__i = 1:numel(a6__n), eval([a6__n{a6__i} ' = a6__box.(a6__n{a6__i});']); end
    a6__v = eval(a6__s);
end

function T = pick(file, ids, label)
    A = jsondecode(fileread(file)); if isstruct(A), A = num2cell(A); end
    T = {};
    for i = 1:numel(ids)
        j = find(cellfun(@(t) strcmp(t.id, ids{i}), A), 1);
        assert(~isempty(j), 'a6: task %s not in %s', ids{i}, file);
        t = A{j}; t.label = label; T{end+1} = t; %#ok<AGROW>
    end
end

function [sys, et, tgt] = sysof(S, element)
    e = mmscore.state.of(S, element);
    tgt = element; if ~isempty(e.passthrough_of), tgt = e.passthrough_of; end
    et = mmscore.state.of(S, tgt);
    sys = mmscore.state.system(S, element);
end

function ok = separable(sys, used)
    ok = true;
    for r = 1:size(sys.R, 1)
        o = unique(sys.owner(used(sys.R(r, used) ~= 0)));
        if numel(o) > 1 || any(startsWith(o, 'lambda:')), ok = false; return; end
    end
end

function up = upstream(S, tm)
    up = {};
    for u = tm.inputs
        s = mmscore.state.of(S, u{1});
        for c = [u, s.anc]
            if strcmp(mmscore.state.of(S, c{1}).kind, 'root_band'), up{end+1} = c{1}; end %#ok<AGROW>
        end
    end
    up = unique(up, 'sorted');
end

function M = Mof(tm)
    M = abs(tm.g_c) + sum(abs(tm.coef)) + max(abs(tm.rem_raw));
end

function o = oivof(tm)
    o = max(tm.rem_nearest(1) - tm.rem_raw(1), tm.rem_raw(2) - tm.rem_nearest(2));
end
