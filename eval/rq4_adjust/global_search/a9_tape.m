function a9_tape(outDir, tasks, nDraw, seed)
%A9_TAPE  Amendment A9, Stage 1 (docs/amendments/A9.md): for each task, the tape for the Python
%   point replay (eval_fix/a9/replay.py) and the agreement draws.
%   tape: per element (ancestors of the rule's element and itself) its kind, symbol, centre,
%   source columns and generator values (root_band), equation indices, pass-through; per equation
%   its class, inputs, affine coefficients/offset, expression (rhs_safe), input names (in_safe),
%   numeric workspace constants and remainder column; tau; the rule's element and kind; the
%   program sources R_e (p3_info); the k = 1 reference D of every element and the remainder
%   records (tm) of every nonlinear equation; the p3_info record (for the padding c_r(1)).
%   draws: NDRAW random k in [0, 1]^|R_e| (rng SEED) and the module's re-propagated value
%   (p3_measure(p3_revise(sc, R_e, k))) and D_e, with the wall time of each re-propagation.
%   Writes OUTDIR/<n>_tape.json and OUTDIR/<n>_draws.json (n = task index), and index.json.
%   Not covered (recorded, the replay refuses): correlation rows, own rows, several equations.
    if nargin < 3, nDraw = 50; end
    if nargin < 4, seed = 20261008; end
    R = mmscore.repoRoot();
    addpath(fullfile(causa_root(), 'eval', 'common', 'harness'));   % CAUSA (approach/adjust is on the path)
    if ~exist(outDir, 'dir'), mkdir(outDir); end
    rng(seed);
    idx = {};
    for ti = 1:numel(tasks)
        t = tasks{ti};
        file = causa_subject(t.file);
        sc = load_mms_scenario(file, t.sid);
        S = mmscore.state.compute(sc);
        rec = p3_info(sc, t);
        Re = cellstr(rec.R_e(:)');
        i0 = find(strcmp(S.symbols, t.element), 1);
        e0 = S.el(i0); tgt = i0;
        if ~isempty(e0.passthrough_of), tgt = find(strcmp(S.symbols, e0.passthrough_of), 1); end
        need = unique([S.anc{tgt}, tgt, i0]);
        U = sc.uncertainties;
        els = struct();
        notes = {};
        for i = need
            e = S.el(i);
            x = struct('symbol', S.symbols{i}, 'kind', e.kind, 'ctr', NaN, 'Gcols', [], 'Gval', [], 'eqs', [], ...
                       'passthrough', -1, 'D_ref', e.D, 'D_status', e.D_status);
            u = find([U.global_row] == i, 1);
            if ~isempty(u), x.ctr = U(u).Z.c(i); end
            if strcmp(e.kind, 'root_band')
                x.Gcols = S.Gcols{i} - 1; x.Gval = full(U(u).Z.G(i, :));   % compute.m: g(Gcols) = Gval
                if ~isempty(S.Aown{i}), notes{end+1} = ['own rows: ' S.symbols{i}]; end %#ok<AGROW>
            end
            q = find([S.eqs.t] == i);
            x.eqs = q - 1;
            if ~isempty(e.passthrough_of), x.passthrough = find(strcmp(S.symbols, e.passthrough_of), 1) - 1; end
            if numel(q) > 1, notes{end+1} = sprintf('%d equations: %s', numel(q), S.symbols{i}); end %#ok<AGROW>
            els.(sprintf('e%d', i - 1)) = x;
        end
        nl = find(strcmp({S.eqs.cls}, 'nonlinear'));
        eqs = struct();
        allq = [];
        fn = fieldnames(els);
        for j = 1:numel(fn), allq = [allq, els.(fn{j}).eqs + 1]; end %#ok<AGROW>
        for q = unique(allq)
            E = S.eqs(q);
            y = struct('t', E.t - 1, 'key', E.key, 'cls', E.cls, 'inputs', E.inputs - 1, 'coeff', E.coeff, ...
                       'offset', E.offset, 'rhs_safe', E.rhs_safe, 'in_safe', {E.in_safe}, 'ws', struct(), 'lamCol', -1, 'tm_ref', struct());
            if isstruct(E.ws)
                w = fieldnames(E.ws);
                for k = 1:numel(w)
                    v = E.ws.(w{k});
                    if isnumeric(v) && isscalar(v), y.ws.(w{k}) = v; end
                end
            end
            if strcmp(E.cls, 'nonlinear')
                y.lamCol = S.P_src + find(nl == q) - 1;
                L = S.el(E.t).lambda; L = L(strcmp({L.eq_key}, E.key));
                if ~isempty(L)
                    y.tm_ref = struct('g_c', L.g_c, 'coef', L.coef, 'rem_raw', L.rem_raw, 'shift', L.shift, 'factor', L.factor, 'centre', L.centre);
                end
            end
            eqs.(sprintf('q%d', q - 1)) = y;
        end
        if ~isempty(S.corrA), notes{end+1} = 'correlation rows'; end
        tape = struct('task', t.id, 'element', t.element, 'kind', t.kind, 'target', tgt - 1, 'tau', S.opts.tau, ...
                      'P_src', S.P_src, 'P', S.P, 'R_e', {Re}, 'elements', els, 'eqs', eqs, 'notes', {notes}, 'rec', rec);
        if strcmp(t.kind, 'mag'), tape.bound = t.eps; else, tape.bound = t.limit; end
        wr(fullfile(outDir, sprintf('%d_tape.json', ti)), jsonencode(tape, 'ConvertInfAndNaN', true));
        dr = struct('k', {}, 'value', {}, 'D', {}, 'wall_s', {});
        for d = 1:nDraw
            k = rand(1, numel(Re));
            t0 = tic; [v, Dd] = p3_measure(p3_revise(sc, Re, k), t.element, t.kind); w = toc(t0);
            dr(end+1) = struct('k', k, 'value', v, 'D', Dd, 'wall_s', w); %#ok<AGROW>
        end
        wr(fullfile(outDir, sprintf('%d_draws.json', ti)), jsonencode(struct('task', t.id, 'R_e', {Re}, 'draws', dr), 'ConvertInfAndNaN', true));
        idx{end+1} = struct('n', ti, 'task', t.id); %#ok<AGROW>
        fprintf('A9 tape: %s (%d elements, %d equations, notes: %s)\n', t.id, numel(fieldnames(els)), numel(unique(allq)), strjoin(notes, '; '));
    end
    wr(fullfile(outDir, 'index.json'), jsonencode(idx));
end

function wr(fn, s)
    f = fopen(fn, 'w'); fprintf(f, '%s', s); fclose(f);
end
