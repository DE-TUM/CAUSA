function g2_batch(tasksFile, outDir, tag, remainderMode)
%G2_BATCH  AADL gate G2 copy of eval/common/harness/p3_batch.m, unchanged except: the exhaustive subset
%   search and the tighten_all bisection are skipped (exponential in the number of sources; no gate uses them),
%   and the code commit is read from the CAUSA root.
%P3_BATCH  RQ3 strategies, both arms (EVAL_DEFINITIONS_ARM2), on a task list:
%   [{id, file, sid, element, kind: 'mag'|'limit_hi', eps | limit}].
%   1. p3_info per task -> <tag>_info.jsonl
%   2. python p3_plan.py (the exact LP choices) -> <tag>_plan.json
%   3. every strategy re-propagated through the module -> <tag>_runs.jsonl
%   No eval/ writes; scenarios are revised in memory only.
%   NESTED FUNCTIONS SHARE THIS WORKSPACE: every loop variable below is unique
%   to its function (ti_main, jr_main / jj_sec, it_bis, mm_exh, qq_exh, jg_gr, jc_gc).
%   REMAINDERMODE (amendments A6, A8): 'scaled' (default), 'fixed' or 'shaped' (A8); passed
%   to p3_plan.py. 'fixed' is the behaviour before A6. A plan that scales a remainder carries
%   the factors t_r, copied into the run record as causa_joint.t.
    if nargin < 4, remainderMode = 'scaled'; end
    assert(any(strcmp(remainderMode, {'scaled', 'fixed', 'shaped'})), 'p3:mode', 'remainder mode %s', remainderMode);
    here = fileparts(mfilename('fullpath'));
    T = jsondecode(fileread(tasksFile)); if isstruct(T), T = num2cell(T); end
    infoF = fullfile(outDir, [tag '_info.jsonl']); planF = fullfile(outDir, [tag '_plan.json']);
    runF = fullfile(outDir, [tag '_runs.jsonl']);
    for ff = {infoF, runF}, stamp_new(ff{1}); end     % form-H stamp; rows keep code_commit (form R)
    for ti_main = 1:numel(T)
        app(infoF, p3_info(load_mms_scenario(causa_subject(T{ti_main}.file), T{ti_main}.sid), T{ti_main}));
    end
    [st, msg] = system(sprintf('python "%s" "%s" "%s" "%s" %s', fullfile(causa_root(), 'approach', 'adjust', 'p3_plan.py'), infoF, planF, tasksFile, remainderMode));
    fprintf('%s', msg);
    if st ~= 0, error('p3:plan', 'p3_plan.py failed'); end
    P = jsondecode(fileread(planF));
    if isstruct(P) && isfield(P, 'tasks'), P = P.tasks; end     % plan JSON: {provenance, tasks}
    if isstruct(P), P = num2cell(P); end
    % provenance: the code commit every row was produced with (user, 2026-10-01)
    [rc, commit] = system(sprintf('git -C "%s" rev-parse --short HEAD', causa_root())); commit = strtrim(commit);
    [rcd, dirty] = system(sprintf('git -C "%s" status --porcelain -- approach eval startup.m', causa_root()));
    if rc ~= 0, commit = 'no-git'; end   % a plain copy without .git (the unpacked zip)
    if rcd == 0 && ~isempty(strtrim(dirty)), commit = [commit '+dirty']; end

    % shared state of the current task (read by the nested functions)
    t = []; p = []; sc0 = []; R = {}; bound = NaN; np = 0; base = NaN;
    for ti_main = 1:numel(T)
        t = T{ti_main}; p = P{ti_main};
        assert(strcmp(p.id, t.id));
        if isfield(p, 'status') && strcmp(p.status, 'element_undefined')
            app(runF, struct('task', t.id, 'status', 'element_undefined')); continue;
        end
        sc0 = load_mms_scenario(causa_subject(t.file), t.sid);
        if strcmp(t.kind, 'mag'), bound = t.eps; else, bound = t.limit; end
        R = names(p.R_e); np = 0;
        base = meas({}, []);
        out = struct('task', t.id, 'code_commit', commit, 'baseline', base, 'bound', bound, 'kind', t.kind);
        % ---------------- arm 1: every single removal (each strategy reads its own choice)
        rm = struct('source', {}, 'value', {}, 'resolved', {});
        for jr_main = 1:numel(R)
            v_main = meas(R(jr_main), 0);
            rm(end+1) = struct('source', R{jr_main}, 'value', v_main, 'resolved', pass(v_main)); %#ok<AGROW>
        end
        out.removal = rm;
        out.causa_secondary = secondary();
        % ---------------- arm 2
        out.causa_joint = joint(p.causa_joint, true);
        out.coef_joint = joint(p.coef_joint, false);
        if isfield(t, 'only') && strcmp(t.only, 'coef_joint')      % amendment A2 re-run
            out = rmfield(out, {'removal', 'causa_secondary', 'causa_joint'});
            out.propagations = np; app(runF, out); continue;
        end
        if isfield(t, 'only') && strcmp(t.only, 'exhaustive')
            out = rmfield(out, {'removal', 'causa_secondary', 'causa_joint', 'coef_joint'});
            out.exhaustive = exhaustive(); out.propagations = np; app(runF, out); continue;
        end
        out.tighten_all = struct('status', 'skipped_g2');
        out.exhaustive = struct('status', 'skipped_g2');
        out.greedy = greedy();
        out.propagations = np;                            % unchanged total, without greedy_contrib (A5)
        np_gc = np; out.greedy_contrib = greedy_contrib(); out.greedy_contrib.propagations = np - np_gc;
        app(runF, out);
    end

    function ok = pass(v)
        ok = ~isnan(v) && v <= bound;                     % exactly as the rule evaluates it
    end

    function v = meas(names, k)
        np = np + 1;
        v = p3_measure(p3_revise(sc0, names, k), t.element, t.kind);
    end

    function c = secondary()
        sec = p.causa_secondary; if isstruct(sec), sec = num2cell(sec); end
        c = {};
        for jj_sec = 1:numel(sec)
            s = sec{jj_sec}; r2 = struct('source', s.source, 'status', s.status);
            if strcmp(s.status, 'ok')
                r2.k = s.k; r2.value = meas({s.source}, s.k); r2.resolved = pass(r2.value); r2.rhat = s.rhat_cert;
            end
            c{end+1} = r2; %#ok<AGROW>
        end
    end

    function r = joint(pj, readback)
        r = struct('status', pj.status);
        if ~strcmp(pj.status, 'ok'), return; end
        fn = fieldnames(pj.k); kv = cellfun(@(n) pj.k.(n), fn)';
        names = cellfun(@(n) unmangle(n, R), fn, 'UniformOutput', false)';
        r.k = pj.k; r.value = meas(names, kv); r.resolved = pass(r.value);
        if isfield(pj, 't'), r.t = pj.t; end             % A6: the remainder factors t_r
        r.cut = sum(1 - kv); r.revised = sum(kv < 1);
        r.models = nmodels(names(kv < 1));
        if readback
            % the read-back check: a second, independent re-propagation from a fresh load
            sc1 = load_mms_scenario(causa_subject(t.file), t.sid);
            v2 = p3_measure(p3_revise(sc1, names, kv), t.element, t.kind); np = np + 1;
            r.value_independent = v2; r.readback_equal = isequal(r.value, v2);
            r.rhat = pj.rhat_cert; r.value_minus_rhat = r.value - pj.rhat_cert;
        end
    end

    function b = bisect(fn)
        grid = 0:0.05:1; gv = arrayfun(fn, grid);
        b = struct('grid', grid, 'grid_values', gv, 'monotone', all(diff(gv) >= 0));
        if ~pass(gv(1)), b.status = 'none'; b.value_at_0 = gv(1); return; end
        if pass(gv(end)), b.status = 'not_violated'; return; end
        lo = 0; hi = 1;
        for it_bis = 1:40
            mid = (lo + hi) / 2;
            if pass(fn(mid)), lo = mid; else, hi = mid; end
        end
        b.f_lo = lo; b.f_hi = hi; b.resolution = hi - lo; b.value_at_lo = fn(lo);
        if b.monotone, b.status = 'ok'; else, b.status = 'non_monotone'; end   % bisection kept, flagged (D5)
    end

    function x = exhaustive()
        % No cap (user, 2026-10-01, after measuring 0.15 s per propagation): sizes in
        % increasing order up to the full 2^n, stopping at the first size with a hit.
        % t.exh_start > 1 resumes a run whose smaller sizes were already searched
        % without a hit (their propagations are added from t.exh_prior_props).
        n = numel(R); start = 1; cnt = 1;                 % size 0 = the baseline, already measured
        if isfield(t, 'exh_start'), start = t.exh_start; cnt = t.exh_prior_props; end
        rest = sum(arrayfun(@(m) nchoosek(n, m), start:n));
        x = struct('status', 'none_found', 'size', NaN, 'subsets', {{}}, 'sizes_completed', start - 1, ...
                   'props', cnt, 'resumed_from', start, 'worst_case_props', cnt + rest, ...
                   'worst_case_over_2h', (cnt + rest) * 0.15 > 7200);
        if pass(base), x.status = 'not_violated'; return; end
        for mm_exh = start:n
            C = nchoosek(1:n, mm_exh); hits = {};
            for qq_exh = 1:size(C, 1)
                v = meas(R(C(qq_exh, :)), zeros(1, mm_exh)); cnt = cnt + 1;
                if pass(v), hits{end+1} = R(C(qq_exh, :)); end %#ok<AGROW>
            end
            x.sizes_completed = mm_exh; x.props = cnt;
            if ~isempty(hits), x.status = 'ok'; x.size = mm_exh; x.subsets = hits; return; end
        end
    end

    function y = greedy()
        if isempty(p.greedy_order), y = struct('status', 'inapplicable_zero_centre'); return; end
        ord = cellstr(p.greedy_order(:)'); removed = {};
        y = struct('status', 'not_met');
        for jg_gr = 1:numel(ord)
            v = meas([removed, ord(jg_gr)], zeros(1, numel(removed) + 1));
            if pass(v)
                last = ord{jg_gr};
                b = bisect(@(f) meas([removed, {last}], [zeros(1, numel(removed)), f]));
                y = struct('status', b.status, 'removed', {removed}, 'last', last, 'bisect', b);
                if isfield(b, 'f_lo')
                    y.value = b.value_at_lo; y.resolved = pass(y.value);
                    y.cut = numel(removed) + (1 - b.f_lo); y.revised = numel(removed) + (b.f_lo < 1);
                    y.models = nmodels([removed, {last}]);
                end
                return;
            end
            removed{end+1} = ord{jg_gr}; %#ok<AGROW>
        end
    end

    function y = greedy_contrib()
        % A5 (pre-registered cde7c70): sources by a_e(s) descending (plan's contrib_order),
        % each set to k_min = 0 cumulatively and re-propagated; the first whose full tightening
        % meets the bound is bisected (same bisect as greedy largest band); the rest stay at 1.
        ord = names(p.contrib_order); removed = {};
        y = struct('status', 'not_met', 'order', {ord});
        for jc_gc = 1:numel(ord)
            v = meas([removed, ord(jc_gc)], zeros(1, numel(removed) + 1));
            if pass(v)
                last = ord{jc_gc};
                b = bisect(@(f) meas([removed, {last}], [zeros(1, numel(removed)), f]));
                y = struct('status', b.status, 'order', {ord}, 'removed', {removed}, 'last', last, 'bisect', b);
                if isfield(b, 'f_lo')
                    y.value = b.value_at_lo; y.resolved = pass(y.value);
                    y.cut = numel(removed) + (1 - b.f_lo); y.revised = numel(removed) + (b.f_lo < 1);
                    y.models = nmodels([removed, {last}]);
                end
                return;
            end
            removed{end+1} = ord{jc_gc}; %#ok<AGROW>
        end
    end

    function n = nmodels(names)
        n = numel(unique(cellfun(@(x) p.models.(matlab.lang.makeValidName(x)), names, 'UniformOutput', false)));
    end
end

function n = unmangle(field, R)
    j = find(strcmp(cellfun(@matlab.lang.makeValidName, R, 'UniformOutput', false), field), 1);
    n = R{j};
end

function c = names(x)
%NAMES  A plan's name list as a cell row; an empty list (jsondecode gives []) is {} (zero-source task).
    if isempty(x), c = {}; else, c = cellstr(x(:)'); end
end

function app(fn, rec)
    f = fopen(fn, 'a'); fprintf(f, '%s\n', jsonencode(rec, 'ConvertInfAndNaN', true)); fclose(f);
end
