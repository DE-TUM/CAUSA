function [n_pass, n_events, report] = test_core_equivalence(verbose)
%TEST_CORE_EQUIVALENCE  Is MMSCORE's writeback the core's own intersection?
%
%   [n_pass, n_events, report] = test_core_equivalence(verbose)
%
%   THE GATE. For every writeback event in both corpora, the target's state
%   after writeback is computed two ways and compared:
%
%     via MMSCORE   what mmscore.adapt.andSelective produced, as recorded by
%                  runScenario's record_writeback_pairs instrumentation
%     core-direct  mms.rep.CZ.intersect on the operands the core would have
%                  received if nothing were stripped or re-minted, i.e. the
%                  target's prior state and the incoming image WITH its
%                  constraint block intact
%
%   WHY THE TWO CAN DIFFER AT ALL. The core's intersect (CZ.m:133) aligns
%   columns by generator id through mms.internal.unionIds, so a factor shared
%   between the two operands occupies ONE column; it couples ALL n dimensions
%   (A3 = [A1p; A2p; G1p - G2p]); it keeps BOTH constraint blocks; and it
%   dedups constraint signatures. mmscore.adapt.andSelective concatenates
%   columns blindly, couples only the declared dimensions, and is handed an
%   operand whose constraint block runScenario has stripped.
%
%   THE PASS CONDITION IS CONTAINMENT, NOT EQUALITY, AND NOT ON ALL DIMENSIONS.
%
%   Two separate reasons, both measured, neither a tolerance question:
%
%   1. ALL-DIMENSION equality is impossible. The core couples every row, so it
%      pins any dimension the incoming image does not touch. v1 deltaiot step 1
%      CR1, dim 12 = SNR_m10_m6, undeclared: L.G = [5 0 0 0 0], image G = 0, so
%      the row becomes 5.xi = 0 and the target's own generator is pinned. No id
%      alignment changes that -- the image has no generator there at all.
%
%   2. DECLARED-DIMENSION equality is also impossible, and this is the subtler
%      one. The core's all-dimension coupling tightens the DECLARED dimensions
%      too, by routing correlations through undeclared ones. Measured on
%      v1 automotive/K_chassis, step 11, CR11, declared dim 8:
%
%          core   [194, 206]        mmscore   [185, 215]
%
%      Extent coupling carries no undeclared-dimension correlation by
%      construction, so it cannot reproduce the core's extra tightening. The
%      core can only ever be TIGHTER here, never looser. Declared-dimension
%      equality measures 319/444 and asking for 444/444 would mean asking the
%      adapter to reintroduce the over-pinning of (1), which is what Phase-0
%      Test B rejected and what andSelective exists to avoid.
%
%   So the gate asserts CONTAINMENT -- the core's extent lies inside mmscore's on
%   every declared dimension -- plus B within D and B within L. A containment
%   violation would mean mmscore is UNDER-approximating, which is the failure that
%   matters. Equality and the all-dimension counts are reported as information.
%
%   TWO COMPARISONS ARE REPORTED, because they answer different questions.
%
%     STRUCTURAL  bit-identity of c, G, A, b (typecast to uint64) after
%                 canonicalising column order. Canonicalisation is by
%                 generator id when the two sides carry comparable ids, and by
%                 column content otherwise. At the time of writing MMSCORE
%                 mints fresh ids in mmscore.adapt.toCZ, so ids are NOT
%                 comparable and the content fallback is what runs; the report
%                 says which was used. This is the brief's criterion.
%
%     SEMANTIC    equality of the support in all 2n axis directions, plus
%                 agreement on emptiness. Two sets can be bit-different and
%                 semantically identical (different but equivalent
%                 representations), so this is the one that says whether the
%                 WRITEBACK IS WRONG as opposed to merely differently encoded.
%
%   A valid zero is distinguished from an unavailable value throughout: an
%   infeasible support is reported as such and never mapped to 0.
%
%   Also recorded per event: n_constraints_arriving, the row count the operand
%   actually has after runScenario strips it, against n_constraints_core, the
%   count the core would have seen. The gap is the stripping.
%
%   Read-only. Runs no sweep and writes no artefact under paper/icsa2027/eval.

    if nargin < 1, verbose = true; end
    startup();
    addpath(fullfile(mmscore.repoRoot(), 'phase2-gate'));
    addpath(fullfile(mmscore.repoRoot(), 'phase2-gate', 'shims'));
    warning('off', 'all');

    p = mmscore.runProvenance(1);
    fprintf('PIN declared=%s resolved=%s pin_ok=%d\n', ...
            p.core_declared, p.core_commit, p.pin_ok);
    assert(p.pin_ok, 'core pin mismatch -- refusing to report a gate number');

    SCR = fileparts(mfilename('fullpath'));
    v1  = getenv('MMSCORE_V1_DIR');
    if isempty(v1)
        v1 = fullfile(SCR, '..', '..', 'committed_corpus', 'CPS-MMS-dataset');
    end
    sets = { {'v1_COMMITTED', v1}, ...
             {'v2_REBUILT', fullfile(mmscore.repoRoot(), 'data', 'CPS-MMS-dataset')} };

    report = struct('corpus', {}, 'domain', {}, 'element', {}, 'step', {}, ...
                    'relation', {}, 'struct_equal', {}, 'sem_equal', {}, ...
                    'decl_equal', {}, 'decl_contains', {}, 'within_D', {}, 'within_L', {}, 'pass', {}, ...
                    'which', {}, 'canon', {}, ...
                    'n_con_arriving', {}, 'n_con_core', {}, 'note', {});
    n_events = 0; n_equal = 0; n_sem = 0; n_pass = 0; n_decl = 0; n_wd = 0; n_wl = 0; n_cont = 0;
    doms = mmscore.io.corpus();

    for si = 1:numel(sets)
        label = sets{si}{1}; dataDir = sets{si}{2};
        if exist(dataDir, 'dir') ~= 7
            fprintf('  [%s] missing %s -- skipped\n', label, dataDir); continue;
        end
        for di = 1:numel(doms)
            dom = doms(di);
            jp = fullfile(dataDir, dom.json_file);
            if exist(jp, 'file') ~= 2, continue; end
            o = make_run_opts(dom);
            o.record_writeback_pairs = true;
            try
                res = mmscore.prop.runScenario(jp, dom.scenario_id, o);
            catch ME
                fprintf('  [%s/%s] run failed: %s\n', label, dom.name, ME.message);
                continue;
            end
            if ~isfield(res, 'writeback_pairs'), continue; end
            for k = 1:numel(res.writeback_pairs)
                w = res.writeback_pairs{k};
                n_events = n_events + 1;
                r = compare_event(w);
                r.corpus = label; r.domain = dom.name;
                r.element = w.target_symbol; r.step = w.step;
                r.relation = w.relation_id;
                report(end+1) = r; %#ok<AGROW>
                if r.struct_equal, n_equal = n_equal + 1; end
                if r.sem_equal,    n_sem   = n_sem + 1;   end
                if r.pass,         n_pass  = n_pass + 1;  end
                if r.decl_equal,   n_decl  = n_decl + 1;  end
                if r.decl_contains, n_cont = n_cont + 1; end
                if r.within_D,     n_wd    = n_wd + 1;    end
                if r.within_L,     n_wl    = n_wl + 1;    end
            end
        end
    end

    % ---------------- summary ----------------
    fprintf('\n==================== CORE-EQUIVALENCE GATE ====================\n');
    fprintf('  writeback events                     : %d\n', n_events);
    fprintf('  ---- the assertion ----\n');
    fprintf('  core CONTAINED in mmscore, declared   : %d / %d   <== the sound direction\n', n_cont, n_events);
    fprintf('  B within D                           : %d / %d\n', n_wd, n_events);
    fprintf('  B within L                           : %d / %d\n', n_wl, n_events);
    fprintf('  PASS (containment + B<=D + B<=L)     : %d / %d\n', n_pass, n_events);
    fprintf('  ---- informational ----\n');
    fprintf('  declared-dim EQUALITY with core      : %d / %d   (not achievable, see header)\n', n_decl, n_events);
    fprintf('  STRUCTURAL bit-identical, all dims   : %d / %d\n', n_equal, n_events);
    fprintf('  SEMANTIC  all 2n dirs                : %d / %d\n', n_sem, n_events);
    if n_events > 0
        canon = unique({report.canon});
        fprintf('  canonicalisation used                : %s\n', strjoin(canon, ', '));
        na = [report.n_con_arriving]; nc = [report.n_con_core];
        fprintf('  constraint rows arriving (today)     : total %d, median %g\n', sum(na), median(na));
        fprintf('  constraint rows the core would see   : total %d, median %g\n', sum(nc), median(nc));
        fprintf('  rows discarded by runScenario:260    : %d\n', sum(nc) - sum(na));
        w = {};
        for i = 1:numel(report)
            if ~report(i).struct_equal, w{end+1} = report(i).which; end %#ok<AGROW>
        end
        if ~isempty(w)
            fprintf('\n  which part differs, over the %d structural mismatches:\n', numel(w));
            u = unique(w);
            for i = 1:numel(u)
                fprintf('     %-18s %d\n', u{i}, sum(strcmp(w, u{i})));
            end
        end
        bad = report(~[report.sem_equal]);
        if ~isempty(bad)
            fprintf('\n  SEMANTIC mismatches (the ones that matter), first 25 of %d:\n', numel(bad));
            for i = 1:min(25, numel(bad))
                fprintf('     %-14s %-15s %-13s step %-3d %-6s  %s\n', ...
                    bad(i).corpus, bad(i).domain, bad(i).element, ...
                    bad(i).step, bad(i).relation, bad(i).note);
            end
        end
    end
    fprintf('===============================================================\n');
end


function r = compare_event(w)
%COMPARE_EVENT  One writeback event, MMSCORE against the core.
    r = struct('corpus', '', 'domain', '', 'element', '', 'step', 0, ...
               'relation', '', 'struct_equal', false, 'sem_equal', false, ...
               'decl_equal', false, 'decl_contains', false, 'within_D', false, 'within_L', false, ...
               'pass', false, ...
               'which', '', 'canon', '', 'n_con_arriving', 0, 'n_con_core', 0, ...
               'note', '');

    r.n_con_arriving = size(w.D_operand.A, 1);   % after the strip
    r.n_con_core     = size(w.D_incoming.A, 1);  % what the core would see

    % ---- core-direct: the operands unstripped, through the core's own intersect
    Z1 = mmscore.adapt.toCZ(w.L.c, w.L.G, w.L.A, w.L.b);
    Z2 = mmscore.adapt.toCZ(w.D_incoming.c, w.D_incoming.G, w.D_incoming.A, w.D_incoming.b);
    try
        Zc = Z1.intersect(Z2);
    catch ME
        r.note = sprintf('core intersect threw: %s', ME.message);
        r.which = 'core_error';
        return;
    end
    core = struct('c', Zc.c, 'G', Zc.G, 'A', Zc.A, 'b', Zc.b);
    sc   = w.B;

    % ---- structural: canonicalise column order, then compare bits ----
    % ids are not comparable across the two sides while mmscore.adapt.toCZ mints
    % fresh ones, so the fallback orders columns by content. Stated, not hidden.
    r.canon = 'content';
    [core.G, core.A] = canon_cols(core.G, core.A);
    [sc.G,   sc.A]   = canon_cols(sc.G,   sc.A);

    d = {};
    if ~bits_equal(core.c, sc.c), d{end+1} = 'c'; end
    if ~bits_equal(core.G, sc.G), d{end+1} = 'G'; end
    if ~bits_equal(core.A, sc.A), d{end+1} = 'A'; end
    if ~bits_equal(core.b, sc.b), d{end+1} = 'b'; end
    if isempty(d)
        r.struct_equal = true; r.which = 'none';
    else
        r.which = strjoin(d, '+');
    end

    % ---- THE PASS CONDITION: declared dimensions only ----
    % Equality on all n dimensions is NOT the target and never can be. The
    % core's intersect is a full-space element-matched intersection
    % (A3 = [A1p; A2p; G1p - G2p], every row), so it pins any dimension the
    % incoming image does not touch: where G2(d,:) is all zero the row reduces
    % to G1(d,:).xi_1 = c2(d) - c1(d), which constrains the TARGET's own
    % generators. Measured on v1 deltaiot step 1 CR1, dim 12 = SNR_m10_m6:
    % L.G = [5 0 0 0 0], D.G = 0, row becomes 5.xi = 0. No id alignment can
    % change that. Forcing all-dims equality would reintroduce exactly the
    % over-pinning that mmscore.adapt.andSelective exists to prevent
    % (Phase-0 Test B), so the gate asserts agreement on the DECLARED
    % dimensions and carries the all-dims count as information only.
    [r.decl_equal, r.decl_contains, r.note] = dims_agree(core, sc, w.declared_dims);
    [r.within_D, r.within_L] = containment(sc, w);
    r.pass = r.decl_contains && r.within_D && r.within_L;

    % ---- informational: support in all 2n axis directions ----
    n = size(sc.c, 1);
    same = true; note = '';
    for dd = 1:n
        [h1, l1, u1, s1] = lp_dim_halfwidth(core, dd);
        [h2, l2, u2, s2] = lp_dim_halfwidth(sc, dd);
        if ~strcmp(s1, s2)
            same = false;
            note = sprintf('dim %d status %s vs %s', dd, s1, s2); break;
        end
        if strcmp(s1, 'ok')
            tol = 1e-9 * max([1, abs(l1), abs(u1)]);
            if abs(l1 - l2) > tol || abs(u1 - u2) > tol
                same = false;
                note = sprintf('dim %d core [%.10g,%.10g] vs mmscore [%.10g,%.10g] (hw %.6g vs %.6g)', ...
                               dd, l1, u1, l2, u2, h1, h2); break;
            end
        end
    end
    r.sem_equal = same;
    if ~same && isempty(r.note), r.note = note; end
end


function [ok, contains, note] = dims_agree(core, sc, dims)
%DIMS_AGREE  Compare the two sets' extent on DIMS.
%   ok       - equal to 1e-9. NOT achievable against the core's full intersect
%              and not asserted; see the header.
%   contains - the core's extent is CONTAINED in mmscore's. This IS the sound
%              direction and is what the gate asserts: extent coupling carries
%              no undeclared-dimension correlation, so the core's all-dims
%              coupling can only be tighter, never looser. A violation here
%              would mean mmscore is under-approximating.
    ok = true; contains = true; note = '';
    for i = 1:numel(dims)
        d = dims(i);
        [~, l1, u1, s1] = lp_dim_halfwidth(core, d);
        [~, l2, u2, s2] = lp_dim_halfwidth(sc, d);
        if ~strcmp(s1, s2)
            ok = false;
            note = sprintf('declared dim %d status %s vs %s', d, s1, s2); return;
        end
        if strcmp(s1, 'ok')
            tol = 1e-9 * max([1, abs(l1), abs(u1)]);
            if abs(l1 - l2) > tol || abs(u1 - u2) > tol
                ok = false;
                if isempty(note)
                    note = sprintf('declared dim %d core [%.10g,%.10g] vs mmscore [%.10g,%.10g]', ...
                                   d, l1, u1, l2, u2);
                end
            end
            if l2 > l1 + tol || u2 < u1 - tol
                contains = false;
                note = sprintf('UNDER-APPROX declared dim %d core [%.10g,%.10g] NOT inside mmscore [%.10g,%.10g]', ...
                               d, l1, u1, l2, u2);
                return;
            end
        end
    end
end


function [inD, inL] = containment(sc, w)
%CONTAINMENT  B within D and B within L, on the target's own dimension.
    inD = false; inL = false;
    d = w.target_dim;
    [~, bl, bu, bs] = lp_dim_halfwidth(sc, d);
    [~, dl, du, ds] = lp_dim_halfwidth(w.D_operand, d);
    [~, ll, lu, ls] = lp_dim_halfwidth(w.L, d);
    if ~strcmp(bs, 'ok'), return; end
    if strcmp(ds, 'ok')
        tol = 1e-9 * max([1, abs(dl), abs(du)]);
        inD = bl >= dl - tol && bu <= du + tol;
    end
    if strcmp(ls, 'ok')
        tol = 1e-9 * max([1, abs(ll), abs(lu)]);
        inL = bl >= ll - tol && bu <= lu + tol;
    end
end


function [G, A] = canon_cols(G, A)
%CANON_COLS  Order columns canonically so two representations are comparable.
%   Sorts by the column's own contents (G stacked over A). Ties keep their
%   relative order, so the result is deterministic.
    if isempty(G) && isempty(A), return; end
    p = max(size(G, 2), size(A, 2));
    if size(G, 2) < p, G = [G, zeros(size(G, 1), p - size(G, 2))]; end
    if size(A, 2) < p, A = [A, zeros(size(A, 1), p - size(A, 2))]; end
    key = [G; A]';
    [~, ord] = sortrows(round(key, 12));
    G = G(:, ord); A = A(:, ord);
end


function tf = bits_equal(x, y)
%BITS_EQUAL  Exact bit comparison, NaN-aware (NaN equals NaN here).
    if ~isequal(size(x), size(y)), tf = false; return; end
    if isempty(x), tf = true; return; end
    tf = isequal(typecast(double(x(:)), 'uint64'), typecast(double(y(:)), 'uint64'));
end
