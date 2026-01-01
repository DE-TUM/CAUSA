function time_e2e_matlab(dir)
%TIME_E2E_MATLAB  Wall time of the MATLAB stages, per violated rule and per library group (prepare_e2e.py lists):
%   propagation  mmscore.state.compute on the scenario (scenario loading excluded)
%   attribution  p3_info (one propagation, then the LPs for every a_e(s) and a_e(lambda)) minus the propagation
%   library      per group, one mmscore.state.taylorRemainder per member quantity (its propagation and attribution
%                at once: the a(s) are its coefficients), summed over the members
%   One untimed warm-up per item; each time is the median of 3. Writes mms_matlab.jsonl and lib_matlab.jsonl.
    T = jsondecode(fileread(fullfile(dir, 'mms_tasks.json'))); if isstruct(T), T = num2cell(T); end
    fid = fopen(fullfile(dir, 'mms_matlab.jsonl'), 'w');
    for it = 1:numel(T)
        t = T{it};
        sc0 = load_mms_scenario(causa_subject(t.file), t.sid);
        tk = struct('id', t.id, 'element', t.element, 'kind', t.kind);
        if strcmp(t.kind, 'mag'), tk.eps = t.bound; else, tk.limit = t.bound; end
        mmscore.state.compute(sc0); p3_info(sc0, tk);                    % warm-up
        tp = zeros(1, 3); ti = zeros(1, 3);
        for r = 1:3
            t0 = tic; mmscore.state.compute(sc0); tp(r) = toc(t0);
            t0 = tic; p3_info(sc0, tk); ti(r) = toc(t0);
        end
        fprintf(fid, '%s\n', jsonencode(struct('subject', t.subject, 'id', t.id, 'propagation_s', median(tp), ...
            'attribution_s', max(0, median(ti) - median(tp)), 'p3_info_s', median(ti))));
    end
    fclose(fid);
    G = jsondecode(fileread(fullfile(dir, 'lib_groups.json'))); if isstruct(G), G = num2cell(G); end
    fid = fopen(fullfile(dir, 'lib_matlab.jsonl'), 'w');
    for ig = 1:numel(G)
        g = G{ig}; M = g.members; if isstruct(M), M = num2cell(M); end
        f = @() lib_all(M);
        f();
        tt = zeros(1, 3);
        for r = 1:3
            t0 = tic; f(); tt(r) = toc(t0);
        end
        fprintf(fid, '%s\n', jsonencode(struct('group', g.group, 'verdict', g.verdict, 'n_members', numel(M), ...
            'propagation_attribution_s', median(tt))));
    end
    fclose(fid);
end

function lib_all(M)
    for j = 1:numel(M)
        m = M{j};
        E = struct('inputs', 1:numel(m.in_safe), 'rhs_safe', m.rhs, 'ws', struct(), 'opt_method', 'bnb');
        E.in_safe = reshape(cellstr(m.in_safe), 1, []);
        mmscore.state.taylorRemainder(E, [m.lo(:), m.hi(:)], E.in_safe, [], 1e-12);
    end
end
