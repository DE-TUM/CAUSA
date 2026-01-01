function a8_lemma_check(outDir, mslTasks, nDraw, seed)
%A8_LEMMA_CHECK  Amendment A8, step 5 (docs/amendments/A8.md): the A6 subjects and draws (same
%   seed, same source order), with t_r computed as the shaped program computes it:
%     u_r = max_j w_{r,j}(k, t) / w_{r,j}(1)   (inputs' block split at k = 1, p3_input_blocks;
%            upstream remainders at w t + c, relations in topological order)
%     class T: t_r = max_i chord_i(u_r) (20 segments of u^2); class M (kink at the centre): t_r = u_r
%   Checked per draw and relation: a_e(lambda_r)(k) <= t_r w_r(1) + c_r(1) (ratio <= 1 + 1e-9;
%   STOP otherwise), c_r(1) = max(tau M + 2 oiv, factor - w) as A6. For class M: the regime at k
%   from the re-propagated input box (kink inside the hull of the kinked argument or not).
%   Also reported: renewed r'(k) against the shaped prediction on the k = 1 system.
%   Writes OUT_DIR/a8_lemma_rows.csv and a8_lemma_summary.csv (first line: runProvenance).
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

    fr = fopen(fullfile(outDir, 'a8_lemma_rows.csv'), 'w'); mmscore.runProvenance(fr);
    fprintf(fr, 'subject,task,draw,relation,class,u_r,t_r,a_lambda_k,w1,c1,bound,ratio,ok,kink_inside_at_k,r_prime,r_hat_shaped,pred_ratio,status\n');
    fs = fopen(fullfile(outDir, 'a8_lemma_summary.csv'), 'w'); mmscore.runProvenance(fs);
    fprintf(fs, 'subject,task,separable,inputs_separable,n_relations,classes,n_sources,n_draws,n_undefined,worst_ratio,stop,regime_M_draws_kink_inside,worst_pred_ratio,note\n');
    fprintf(fs, 'fixture L01,L01,n/a,n/a,0,,0,0,0,,,,,"synthetic record (no relation): nothing to re-propagate; graded in test_a8_units.py"\n');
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
        rel = struct('owner', {}, 'key', {}, 'cls', {}, 'w1', {}, 'c1', {}, 'wf', {}, 'cf', {}, 'blocks', {}, 'up', {}, 'kinkarg', {}, 'K', {});
        insep = true;
        for j = used(isLam(used))
            key = own{j}(numel('lambda:') + 1:end);
            tm = et1.lambda(strcmp({et1.lambda.eq_key}, key));
            wr = (tm.rem_nearest(2) - tm.rem_nearest(1)) / 2;
            cr = max(tm.tau * Mof(tm) + 2 * oivof(tm), tm.factor - wr);
            g1 = abs(sys1.g(j));
            blk = cellfun(@(u) p3_input_blocks(S1, u), tm.inputs, 'UniformOutput', false);
            insep = insep && all(cellfun(@(b) b.separable, blk));
            cls = 'T'; ka = ''; K = NaN;
            tok = regexp(tm.expr_safe, '^\s*(min|max)\s*\((.*),\s*([-+0-9.eE]+)\s*\)\s*$', 'tokens', 'once');
            if ~isempty(tok), cls = 'M'; ka = tok{2}; K = str2double(tok{3}); end
            rel(end+1) = struct('owner', own{j}, 'key', key, 'cls', cls, 'w1', g1 * wr / tm.factor, ...
                'c1', g1 * cr / tm.factor, 'wf', wr / tm.factor, 'cf', cr / tm.factor, 'blocks', {blk}, ...
                'up', {upstream(S1, tm)}, 'kinkarg', ka, 'K', K); %#ok<AGROW>
        end
        rel = topo(rel);
        srcs = unique([own(used(~isLam(used) & ~cellfun(@isempty, own(used)))), rel.up], 'sorted');
        worst = 0; nU = 0; wp = 0; nIn = 0;
        for d = 1:nDraw
            k = rand(1, numel(srcs));
            [u, t] = shape(rel, srcs, k);
            try
                Sk = mmscore.state.compute(p3_revise(sc, srcs, k));
                [sysk, etk] = sysof(Sk, tk.element);
                rp = mmscore.state.hw(mmscore.state.of(Sk, tgt), 'D');
            catch ME
                nU = nU + 1;
                fprintf(fr, '%s,%s,%d,,,,,,,,,,,,,,,"undefined: %s"\n', tk.label, tk.id, d, strrep(ME.message, '"', ''));
                continue;
            end
            gs = sys1.g;
            for j = used(~isLam(used))
                q = find(strcmp(srcs, own{j}), 1); if ~isempty(q), gs(j) = gs(j) * k(q); end
            end
            for r = 1:numel(rel)
                j = find(strcmp(own, rel(r).owner), 1);
                gs(j) = sign(sys1.g(j)) * (t(r) * rel(r).w1 + rel(r).c1);
            end
            [lo, hi] = mmscore.state.xiRange(gs, 0, sys1.R, sys1.rhs, false);
            rh = (hi - lo) / 2; pr = rp / rh; wp = max(wp, pr);
            for r = 1:numel(rel)
                jk = find(strcmp(sysk.owner, rel(r).owner), 1);
                ak = 0; if ~isempty(jk), ak = abs(sysk.g(jk)); end
                b = t(r) * rel(r).w1 + rel(r).c1; ratio = ak / b;
                worst = max(worst, ratio);
                kin = '';
                if strcmp(rel(r).cls, 'M')
                    tmk = etk.lambda(strcmp({etk.lambda.eq_key}, rel(r).key));
                    [alo, ahi] = argrange(tmk, rel(r).kinkarg);
                    inside = alo <= rel(r).K && rel(r).K <= ahi; kin = sprintf('%d', inside); nIn = nIn + inside;
                end
                fprintf(fr, '%s,%s,%d,"%s",%s,%.17g,%.17g,%.17g,%.17g,%.17g,%.17g,%.17g,%d,%s,%.17g,%.17g,%.17g,ok\n', ...
                    tk.label, tk.id, d, rel(r).key, rel(r).cls, u(r), t(r), ak, rel(r).w1, rel(r).c1, b, ratio, ...
                    ratio <= 1 + 1e-9, kin, rp, rh, pr);
            end
        end
        fprintf(fs, '%s,%s,%d,%d,%d,"%s",%d,%d,%d,%.17g,%d,%d,%.17g,""\n', tk.label, tk.id, sep, insep, numel(rel), ...
            strjoin({rel.cls}, ' '), numel(srcs), nDraw, nU, worst, worst > 1 + 1e-9, nIn, wp);
        fprintf('A8 step 5: %s %s worst %.12g undefined %d kink-inside draws %d pred %.6g\n', tk.label, tk.id, worst, nU, nIn, wp);
    end
    fclose(fr); fclose(fs);
end

function [u, t] = shape(rel, srcs, k)
%SHAPE  u_r and t_r as the program derives them (smallest feasible values), in rel's order.
    u = zeros(1, numel(rel)); t = zeros(1, numel(rel));
    for r = 1:numel(rel)
        for b = rel(r).blocks
            B = b{1};
            if ~(B.hw > 0), continue; end
            w = 0;
            for q = 1:numel(B.owners)
                o = B.owners{q}; a = B.a(q);
                rr = find(strcmp({rel.owner}, o), 1);
                if startsWith(o, 'lambda:')
                    if ~isempty(rr) && rr < r, w = w + a * (rel(rr).wf * t(rr) + rel(rr).cf);
                    else, w = w + a; end
                else
                    s = find(strcmp(srcs, o), 1);
                    if isempty(s), w = w + a; else, w = w + a * k(s); end
                end
            end
            u(r) = max(u(r), w / B.hw);
        end
        if strcmp(rel(r).cls, 'T')
            ai = (0:19) / 20; bi = (1:20) / 20;
            t(r) = max([0, (ai + bi) * u(r) - ai .* bi]);
        else
            t(r) = u(r);
        end
    end
end

function rel = topo(rel)
%TOPO  upstream relations first (an input block owned by another relation's remainder).
    n = numel(rel); done = false(1, n); ord = zeros(1, 0);
    while numel(ord) < n
        moved = false;
        for r = find(~done)
            dep = {};
            for b = rel(r).blocks, dep = [dep, b{1}.owners(startsWith(b{1}.owners, 'lambda:'))]; end %#ok<AGROW>
            idx = find(ismember({rel.owner}, dep));
            if all(done(idx)), ord(end+1) = r; done(r) = true; moved = true; end %#ok<AGROW>
        end
        if ~moved, error('a8:cycle', 'remainder dependency cycle'); end
    end
    rel = rel(ord);
end

function [lo, hi] = argrange(tm, arg)
%ARGRANGE  The kinked argument's range over the relation's input hull (interval arithmetic).
    for j = 1:numel(tm.in_safe)
        arg = regexprep(arg, ['(?<![A-Za-z0-9_])' tm.in_safe{j} '(?![A-Za-z0-9_])'], sprintf('zzin%dzz', j));
    end
    box = struct();
    for j = 1:numel(tm.in_safe), box.(sprintf('zzin%dzz', j)) = mmscore.state.oiv(tm.hull(j, 1), tm.hull(j, 2)); end
    v = evalbox(regexprep(arg, '(?<![A-Za-z0-9_.])(\d+(\.\d+)?([eE][+-]?\d+)?)', 'mmscore.state.oiv.lit(''$1'')'), box);
    lo = v.lo; hi = v.hi;
end

function a8__v = evalbox(a8__s, a8__box)
    a8__n = fieldnames(a8__box);
    for a8__i = 1:numel(a8__n), eval([a8__n{a8__i} ' = a8__box.(a8__n{a8__i});']); end
    a8__v = eval(a8__s);
end

function T = pick(file, ids, label)
    A = jsondecode(fileread(file)); if isstruct(A), A = num2cell(A); end
    T = {};
    for i = 1:numel(ids)
        j = find(cellfun(@(t) strcmp(t.id, ids{i}), A), 1);
        assert(~isempty(j), 'a8: task %s not in %s', ids{i}, file);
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
