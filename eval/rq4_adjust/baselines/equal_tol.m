function equal_tol(tasksFile, outFile)
%EQUAL_TOL  Equal-tolerance allocation (Chase & Parkinson) by renewed propagation: every source's half-width hw_s is
%   reduced by the same delta, k_s = max(0, 1 - delta/hw_s); the smallest delta for which the rule holds (p3_measure on
%   p3_revise, as the harness's tighten_all) is found on a grid of 21 values of delta in [0, max hw_s] (monotonicity
%   check) and by bisection to 1e-12 * max hw_s. TASKSFILE: matlab_tasks.json of tol_alloc.py. One JSON line per task.
    T = jsondecode(fileread(tasksFile)); if isstruct(T), T = num2cell(T); end
    fid = fopen(outFile, 'w');
    for it = 1:numel(T)
        t = T{it}; t0 = tic; np = 0;
        names = cellstr(t.names)'; hw = t.hw(:)';
        sc0 = load_mms_scenario(causa_subject(t.file), t.sid);
        dmax = max(hw);
        kof = @(d) max(0, 1 - d ./ hw);
        grid = linspace(0, dmax, 21); ok = false(1, 21); val = NaN(1, 21);
        for ig = 1:21
            val(ig) = meas(grid(ig)); ok(ig) = ~isnan(val(ig)) && val(ig) <= t.bound;
        end
        mono = all(~ok(1:end-1) | ok(2:end));         % feasible at delta implies feasible above delta
        rec = struct('id', t.id, 'monotone', mono, 'grid_values', val);
        if ok(1)
            d = 0;
        elseif ~ok(end)
            d = NaN;
        else
            hi = grid(find(ok, 1)); lo = grid(find(ok, 1) - 1);
            while hi - lo > 1e-12 * dmax
                m = (lo + hi) / 2;
                v = meas(m);
                if ~isnan(v) && v <= t.bound, hi = m; else, lo = m; end
            end
            d = hi;
        end
        rec.delta = d; rec.meets = ~isnan(d);
        if ~isnan(d)
            k = kof(d); rec.k = k; rec.tightening = sum(1 - k); rec.value = meas(d);
        end
        rec.propagations = np; rec.wall_s = toc(t0);
        fprintf(fid, '%s\n', jsonencode(rec));
        fprintf('%s delta %g tightening %g meets %d monotone %d (%d propagations, %.1f s)\n', t.id, d, ...
            sum(1 - kof(d)), rec.meets, mono, np, rec.wall_s);
    end
    fclose(fid);

    function v = meas(d)
        np = np + 1;
        v = p3_measure(p3_revise(sc0, names, kof(d)), t.element, t.kind);
    end
end
