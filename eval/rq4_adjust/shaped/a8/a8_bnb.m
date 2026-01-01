function a8_bnb(outFile, tasks, maxProps, gapTol)
%A8_BNB  Amendment A8, step 8 (evaluation only; nothing enters the program): reference optimum of
%   min sum_s (1 - k_s) over k in [0, 1]^|S| s.t. the re-propagated magnitude r'(k) <= eps, by
%   branch and bound over boxes [lo, hi] of k (S = the program's R_e, |S| <= 5):
%     lower bound of a box   sum (1 - hi)
%     r'(hi) <= eps          the box is solved at hi (incumbent)
%     r'(lo) >  eps          the box is pruned
%     otherwise              split the widest coordinate at its midpoint
%   Best-first by lower bound; stop when incumbent - smallest open lower bound <= GAPTOL
%   (default 0.01) or after MAXPROPS re-propagations (default 20000; then reported as such).
%   The two pruning rules assume r' is non-decreasing in every k_s (stated, not proven); a
%   corner pair contradicting it (lo feasible above an infeasible hi is impossible by order, so
%   the check is: a feasible point dominated componentwise by an infeasible one) is counted.
%   Corners are cached: one re-propagation per new corner. TASKS: cell of task structs; an
%   optional field 'seeds' (rows of k in R_e order: known revisions such as the shaped program's
%   k, tighten-all and the greedy revisions) is re-propagated first as starting incumbents.
%   Progress (propagations, incumbent, lower bound) is printed every 250 propagations.
%   Writes OUTFILE (first line: mmscore.runProvenance): one row per task.
    if nargin < 3 || isempty(maxProps), maxProps = 20000; end
    if nargin < 4, gapTol = 0.01; end
    R = mmscore.repoRoot();
    addpath(fullfile(causa_root(), 'eval', 'common', 'harness'));   % CAUSA (approach/adjust is on the path)
    f = fopen(outFile, 'w'); mmscore.runProvenance(f);
    fprintf(f, 'task,n_sources,sources,eps,optimum_total_tightening,k_opt,lower_bound,gap,status,nodes,propagations,monotonicity_violations,wall_s\n');
    for i = 1:numel(tasks)
        t = tasks{i};
        file = causa_subject(t.file);
        sc = load_mms_scenario(file, t.sid);
        rec = p3_info(sc, t);
        S = cellstr(rec.R_e(:)'); n = numel(S);
        assert(n <= 5, 'a8: %s has %d sources', t.id, n);
        if strcmp(t.kind, 'mag'), eps_ = t.eps; else, eps_ = t.limit; end
        cache = containers.Map('KeyType', 'char', 'ValueType', 'double');
        feasPts = zeros(0, n); infPts = zeros(0, n); nViol = 0;
        t0 = tic;
        best = Inf; kbest = []; nodes = 0;
        if isfield(t, 'seed_order'), assert(isequal(cellstr(t.seed_order(:)'), S), 'a8: seed order differs from R_e'); end
        if isfield(t, 'seeds') && ~isempty(t.seeds)       % known revisions, re-propagated (evaluation only)
            sd = t.seeds; if iscell(sd), sd = cell2mat(cellfun(@(x) x(:)', sd, 'UniformOutput', false)); end
            for q = 1:size(sd, 1)
                if feas(sd(q, :)) && sum(1 - sd(q, :)) < best, best = sum(1 - sd(q, :)); kbest = sd(q, :); end
            end
        end
        lastLog = 0;
        open = struct('lo', zeros(1, n), 'hi', ones(1, n), 'lb', 0);
        status = 'gap_reached';
        while ~isempty(open)
            [~, q] = min([open.lb]); nd = open(q); open(q) = [];
            lbmin = min([nd.lb, open.lb]);
            if cache.Count - lastLog >= 250                  % progress: propagations, incumbent, lower bound
                lastLog = cache.Count;
                fprintf('A8 step 8 progress: %s props %d incumbent %.6g lower %.6g open %d %.1f s\n', t.id, cache.Count, best, lbmin, numel(open) + 1, toc(t0));
            end
            if best - lbmin <= gapTol, open(end+1) = nd; break; end %#ok<AGROW>
            if cache.Count >= maxProps, open(end+1) = nd; status = 'cap_reached'; break; end %#ok<AGROW>
            nodes = nodes + 1;
            if nd.lb >= best - gapTol, continue; end
            if feas(nd.hi)
                v = sum(1 - nd.hi);
                if v < best, best = v; kbest = nd.hi; end
                continue;
            end
            if ~feas(nd.lo), continue; end
            [~, c] = max(nd.hi - nd.lo); m = (nd.lo(c) + nd.hi(c)) / 2;
            a = nd; a.hi(c) = m; a.lb = sum(1 - a.hi);
            b = nd; b.lo(c) = m; b.lb = sum(1 - b.hi);
            open(end+1) = a; open(end+1) = b; %#ok<AGROW>
        end
        lb = best; if ~isempty(open), lb = min([open.lb, best]); end
        fprintf(f, '%s,%d,"%s",%.17g,%.17g,"%s",%.17g,%.17g,%s,%d,%d,%d,%.1f\n', t.id, n, strjoin(S, ' '), eps_, best, ...
            strjoin(arrayfun(@(x) sprintf('%.6g', x), kbest, 'UniformOutput', false), ' '), lb, best - lb, status, ...
            nodes, cache.Count, nViol, toc(t0));
        fprintf('A8 step 8: %s optimum %.6g gap %.3g nodes %d props %d %s %.1f s\n', t.id, best, best - lb, nodes, cache.Count, status, toc(t0));
    end
    fclose(f);

    function ok = feas(k)
        key = sprintf('%.17g,', k);
        if isKey(cache, key)
            ok = cache(key) <= eps_; return;
        end
        v = p3_measure(p3_revise(sc, S, k), t.element, t.kind);
        if isnan(v), v = Inf; end
        cache(key) = v;
        ok = v <= eps_;
        if ok
            if any(all(infPts <= k, 2)), nViol = nViol + 1; end      % feasible above an infeasible point
            feasPts(end+1, :) = k;
        else
            if any(all(feasPts >= k, 2)), nViol = nViol + 1; end      % infeasible below a feasible point
            infPts(end+1, :) = k;
        end
    end
end
