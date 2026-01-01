function time_attr_whatif(tasksFile, outFile)
%TIME_ATTR_WHATIF  Wall time per violated multi-source rule of CAUSA's attribution against what-if analysis.
%   attribution: p3_info (one propagation, then the LPs for a_e(s) of every source and a_e(lambda));
%                libraries: one mmscore.state.taylorRemainder on the full box (all a(s) are its coefficients)
%   what-if:     one renewed propagation per source with that source removed (k_s = 0), p3_measure(p3_revise(...));
%                libraries: one taylorRemainder per source with that source fixed at its centre
%   Scenario loading is outside the timed region; one untimed warm-up per rule; each measure is the median of 3.
%   TASKSFILE: prepare_timing.py. One JSON line per rule to OUTFILE.
    T = jsondecode(fileread(tasksFile)); if isstruct(T), T = num2cell(T); end
    fid = fopen(outFile, 'w');
    for it = 1:numel(T)
        t = T{it}; names = cellstr(t.names)';
        if strcmp(t.subject, 'libraries')
            E = struct('inputs', 1:numel(t.in_safe), 'rhs_safe', t.rhs, 'ws', struct(), 'opt_method', 'bnb');
            E.in_safe = reshape(cellstr(t.in_safe), 1, []);
            H = [t.lo(:), t.hi(:)];
            fa = @() mmscore.state.taylorRemainder(E, H, E.in_safe, [], 1e-12);
            fw = @() lib_whatif(E, H);
        else
            sc0 = load_mms_scenario(causa_subject(t.file), t.sid);
            tk = struct('id', t.id, 'element', t.element, 'kind', t.kind);
            if strcmp(t.kind, 'mag'), tk.eps = t.bound; else, tk.limit = t.bound; end
            fa = @() p3_info(sc0, tk);
            fw = @() mms_whatif(sc0, names, t.element, t.kind);
        end
        fa(); fw();                                       % warm-up
        ta = zeros(1, 3); tw = zeros(1, 3);
        for r = 1:3
            t0 = tic; fa(); ta(r) = toc(t0);
            t0 = tic; fw(); tw(r) = toc(t0);
        end
        fprintf(fid, '%s\n', jsonencode(struct('subject', t.subject, 'id', t.id, 'n_sources', numel(names), ...
            'attribution_s', median(ta), 'whatif_s', median(tw))));
        fprintf('%s %s: attribution %.3f s, what-if %.3f s (%d sources)\n', t.subject, t.id, median(ta), median(tw), numel(names));
    end
    fclose(fid);
end

function mms_whatif(sc0, names, element, kind)
    for j = 1:numel(names)
        p3_measure(p3_revise(sc0, names(j), 0), element, kind);
    end
end

function lib_whatif(E, H)
    for j = 1:size(H, 1)
        Hj = H; c = mean(H(j, :)); Hj(j, :) = [c c];
        mmscore.state.taylorRemainder(E, Hj, E.in_safe, [], 1e-12);
    end
end
