function a6_mag_detail(outFile, nDraw, seed)
%A6_MAG_DETAIL  Amendment A6, step-1 check (d), broken down per operation for R-WIND-1 (the only
%   step-1 subject with a min/max remainder): the same draws as a6_lemma_check (R-WIND-1 is its
%   first subject; same seed, same source order), and for every operation of the error term
%   whose magnitude ratio (at k over at k = 1) exceeds 1: its position, whether it is a literal
%   (a6_trackiv.lit), whether its value is an exact power of two at k and at 1, and both
%   magnitudes. Summary lines: the largest ratio overall, over non-literal operations, and over
%   operations that are not exact powers of two. Writes OUTFILE (first line: runProvenance).
    if nargin < 2, nDraw = 50; end
    if nargin < 3, seed = 20261008; end
    R = mmscore.repoRoot();
    addpath(fullfile(causa_root(), 'eval', 'common', 'harness'));   % CAUSA (approach/adjust is on the path)
    A = jsondecode(fileread(fullfile(causa_root(), 'eval', 'common', 'harness', 'tasks_original', 'v21.json'))); if isstruct(A), A = num2cell(A); end
    t = A{cellfun(@(x) strcmp(x.id, 'v21/wind_turbine/R-WIND-1'), A)};
    sc = load_mms_scenario(causa_subject(t.file), t.sid);
    S1 = mmscore.state.compute(sc);
    e = mmscore.state.of(S1, t.element); tgt = t.element; if ~isempty(e.passthrough_of), tgt = e.passthrough_of; end
    sys1 = mmscore.state.system(S1, t.element); et1 = mmscore.state.of(S1, tgt);
    own = sys1.owner; used = find(sys1.g ~= 0 | any(sys1.R ~= 0, 1)); isLam = startsWith(own, 'lambda:');
    lam = used(isLam(used)); assert(numel(lam) == 1, 'R-WIND-1: one remainder expected');
    key = own{lam}(numel('lambda:') + 1:end);
    tm1 = et1.lambda(strcmp({et1.lambda.eq_key}, key));
    up = {};
    for u = tm1.inputs
        s = mmscore.state.of(S1, u{1});
        for c = [u, s.anc]
            if strcmp(mmscore.state.of(S1, c{1}).kind, 'root_band'), up{end+1} = c{1}; end %#ok<AGROW>
        end
    end
    srcs = unique([own(used(~isLam(used) & ~cellfun(@isempty, own(used)))), unique(up, 'sorted')], 'sorted');
    [m1, l1] = mags(tm1);
    f = fopen(outFile, 'w'); mmscore.runProvenance(f);
    fprintf(f, 'draw,op,is_literal,pow2_at_1,pow2_at_k,mag_1,mag_k,ratio\n');
    rng(seed); mx = 0; mxNL = 0; mxNP = 0;
    for d = 1:nDraw
        k = rand(1, numel(srcs));
        Sk = mmscore.state.compute(p3_revise(sc, srcs, k));
        ek = mmscore.state.of(Sk, tgt);
        tmk = ek.lambda(strcmp({ek.lambda.eq_key}, key));
        [mk, lk] = mags(tmk);
        if numel(mk) ~= numel(m1) || ~isequal(lk, l1), fprintf(f, '%d,,,,,,,"operations not paired"\n', d); continue; end
        for i = 1:numel(m1)
            if m1(i) == 0, continue; end
            r = mk(i) / m1(i);
            mx = max(mx, r);
            p1 = ispow2(m1(i)); pk = ispow2(mk(i)); isl = any(l1 == i);
            if ~isl, mxNL = max(mxNL, r); end
            if ~(p1 && pk), mxNP = max(mxNP, r); end
            if r > 1
                fprintf(f, '%d,%d,%d,%d,%d,%.17g,%.17g,%.17g\n', d, i, isl, p1, pk, m1(i), mk(i), r);
            end
        end
    end
    fprintf(f, '# summary: max ratio %.17g; over non-literal operations %.17g; over operations not an exact power of two at both %.17g\n', mx, mxNL, mxNP);
    fclose(f);
    fprintf('A6 (d) detail: max %.6g, non-literal %.6g, not power of two %.6g\n', mx, mxNL, mxNP);
end

function [m, li] = mags(tm)
    global A6_TRACK A6_LITIDX %#ok<GVMIS>
    A6_TRACK = []; A6_LITIDX = [];
    box = struct();
    for j = 1:size(tm.hull, 1), box.(sprintf('zzin%dzz', j)) = a6_trackiv(tm.hull(j, 1), tm.hull(j, 2)); end
    A6_TRACK = []; A6_LITIDX = [];                       % the inputs themselves are not operations
    evalbox(strrep(tm.err_expr, 'mmscore.state.oiv.lit', 'a6_trackiv.lit'), box);
    m = A6_TRACK; li = A6_LITIDX;
end

function a6__v = evalbox(a6__s, a6__box)
    a6__n = fieldnames(a6__box);
    for a6__i = 1:numel(a6__n), eval([a6__n{a6__i} ' = a6__box.(a6__n{a6__i});']); end
    a6__v = eval(a6__s);
end

function b = ispow2(x)
    [fr, ~] = log2(x); b = x > 0 && fr == 0.5;
end
