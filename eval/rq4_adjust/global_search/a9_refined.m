function a9_refined(outDir, tasks)
%A9_REFINED  Amendment A9, Stage 2 (docs/amendments/A9.md): the `refined` mode, a trust-region
%   refinement from the A8 shaped solution. Per task:
%     start   k0 = the A8 shaped program on the k = 1 export (a9_plan_base.py with k^up = 1)
%     round i k^up = min(1, k_i + delta), delta from 0.25;
%             one propagation at k^up and its export (p3_info, A8 input blocks);
%             source centres of the export must equal the k = 1 export to 1e-12 relative (STOP
%             otherwise); the relations' input centres may move (recorded; user 2026-10-08, (b));
%             the A8 shaped program relative to the base (a9_plan_base.py), certified C2 then C3;
%             one re-propagation at the returned k: r' <= eps (STOP otherwise); for the Stage-1 gate
%             subjects (task field 'tape') the bit-identical point replay instead (user 2026-10-08);
%             accept if sum (1 - k) improves; keep delta if some k_s = k^up_s < 1, else halve it;
%             on no improvement keep the iterate and halve delta.
%     stop    delta < 0.01, improvement < 0.5 % in two consecutive rounds, or 10 rounds.
%   A STOP ends the run (error a9:STOP after the records written so far).
%   Writes OUTDIR/refined_rounds.jsonl (one line per round) and refined.jsonl (one per task),
%   each starting with mmscore.runProvenance. TASKS: cell of task structs.
    R = mmscore.repoRoot();
    addpath(fullfile(causa_root(), 'eval', 'common', 'harness'));   % CAUSA (approach/adjust is on the path)
    if ~exist(outDir, 'dir'), mkdir(outDir); end
    rf = fullfile(outDir, 'refined_rounds.jsonl'); ff = fullfile(outDir, 'refined.jsonl');
    for fn = {rf, ff}, f = fopen(fn{1}, 'w'); mmscore.runProvenance(f); fclose(f); end
    tmp = tempname; mkdir(tmp);
    py = fullfile(causa_root(), 'approach', 'replay', 'a9_plan_base.py');
    for i = 1:numel(tasks)
        t = tasks{i}; t0 = tic; nprop = 0; nrep = 0;
        file = causa_subject(t.file);
        sc = load_mms_scenario(file, t.sid);
        if strcmp(t.kind, 'mag'), eps_ = t.eps; else, eps_ = t.limit; end
        rec1 = p3_info(sc, t); nprop = nprop + 1;
        Re = cellstr(rec1.R_e(:)');
        seed = 'A8 shaped'; if isfield(t, 'seed'), seed = t.seed; end
        if isfield(t, 'start_k') && ~isempty(t.start_k)
            % A9 follow-up (user 2026-10-08): start from a given revision (greedy by contribution);
            % it carries no LP certificate, only its re-propagation below
            k = ones(1, numel(Re));
            for j = 1:numel(Re), if isfield(t.start_k, Re{j}), k(j) = t.start_k.(Re{j}); end, end
            P = struct('status', 'ok', 'candidate', 'none (given start)', 'gap', NaN, 'rhat_cert', NaN);
        else
            P = plan(rec1, t, ones(1, numel(Re)), Re);
            if ~strcmp(P.status, 'ok')
                app(ff, struct('task', t.id, 'seed', seed, 'status', ['start_' P.status], 'wall_s', toc(t0), 'propagations', nprop)); continue;
            end
            k = kvec(P.k, Re);
        end
        obj = sum(1 - k);
        v = meas(k);
        if ~(v <= eps_), app(ff, struct('task', t.id, 'status', 'STOP_start_rprime', 'r_prime', v)); error('a9:STOP', '%s: start r'' %.17g > eps', t.id, v); end
        app(rf, struct('task', t.id, 'seed', seed, 'round', 0, 'delta', NaN, 'kup', ones(1, numel(Re)), 'k', k, 'objective', obj, ...
            'accepted', true, 'r_prime', v, 'candidate', P.candidate, 'gap', P.gap, 'sources', {Re}));
        start = struct('k', k, 'objective', obj, 'r_prime', v, 'candidate', P.candidate, 'gap', P.gap);
        delta = 0.25; small = 0; rounds = 0; why = '';
        best = struct('k', k, 'objective', obj, 'r_prime', v, 'candidate', P.candidate, 'gap', P.gap, 'rhat', P.rhat_cert, 'round', 0);
        while true
            if delta < 0.01, why = 'delta < 0.01'; break; end
            if small >= 2, why = 'improvement < 0.5 % in two consecutive rounds'; break; end
            if rounds >= 10, why = '10 rounds'; break; end
            rounds = rounds + 1;
            kup = min(1, k + delta);
            scu = p3_revise(sc, Re, kup);
            recu = p3_info(scu, t); nprop = nprop + 1;
            [dc, dl] = centres(rec1, recu);
            if dc > 1e-12                    % user 2026-10-08, option (b): source centres only; the
                                             % relations' input centres may move (recorded, dl)
                app(rf, struct('task', t.id, 'round', rounds, 'delta', delta, 'kup', kup, 'status', 'STOP_centres', ...
                    'source_centre_reldiff', dc, 'relation_centre_reldiff', dl));
                error('a9:STOP', '%s round %d: centres differ (sources %.3g, relation inputs %.3g)', t.id, rounds, dc, dl);
            end
            Pu = plan(recu, t, kup, Re);
            row = struct('task', t.id, 'seed', seed, 'round', rounds, 'delta', delta, 'kup', kup, 'status', Pu.status, ...
                'source_centre_reldiff', dc, 'relation_centre_reldiff', dl);
            if strcmp(Pu.status, 'ok')
                kn = kvec(Pu.k, Re); on = sum(1 - kn);
                vn = meas(kn);
                row.k = kn; row.objective = on; row.r_prime = vn; row.candidate = Pu.candidate; row.gap = Pu.gap;
                row.rhat = Pu.rhat_cert;
                if ~(vn <= eps_)
                    row.status = 'STOP_rprime'; app(rf, row);
                    error('a9:STOP', '%s round %d: r'' %.17g > eps %.17g', t.id, rounds, vn, eps_);
                end
                if on < obj
                    imp = (obj - on) / obj;
                    atb = any(kn >= kup * (1 - 1e-9) & kup < 1);
                    k = kn; obj = on; row.accepted = true; row.improvement = imp;
                    best = struct('k', kn, 'objective', on, 'r_prime', vn, 'candidate', Pu.candidate, 'gap', Pu.gap, 'rhat', Pu.rhat_cert, 'round', rounds);
                    if ~atb, delta = delta / 2; end
                    if imp < 0.005, small = small + 1; else, small = 0; end
                else
                    row.accepted = false; row.improvement = 0; delta = delta / 2; small = small + 1;
                end
            else
                row.accepted = false; row.improvement = 0; delta = delta / 2; small = small + 1;
            end
            app(rf, row);
        end
        app(ff, struct('task', t.id, 'seed', seed, 'status', 'ok', 'sources', {Re}, 'start_k', start.k, 'start_objective', start.objective, ...
            'start_r_prime', start.r_prime, 'k', best.k, 'objective', best.objective, 'r_prime', best.r_prime, 'eps', eps_, ...
            'candidate', best.candidate, 'gap', best.gap, 'rhat', best.rhat, 'accepted_round', best.round, 'rounds', rounds, ...
            'stop_rule', why, 'propagations', nprop, 'replays', nrep, 'wall_s', toc(t0)));
        fprintf('A9 refined: %s objective %.6g -> %.6g (%d rounds, %s) %.1f s\n', t.id, start.objective, best.objective, rounds, why, toc(t0));
    end

    function v = meas(kk)
        % the iterate check: the bit-identical point replay for the Stage-1 gate subjects (task field
        % 'tape'; user 2026-10-08), the module's re-propagation otherwise
        if isfield(t, 'tape') && ~isempty(t.tape)
            fk = fullfile(tmp, 'k.json'); fo = fullfile(tmp, 'rv.json');
            m = struct(); for j = 1:numel(Re), m.(Re{j}) = kk(j); end
            wr(fk, jsonencode(m));
            [st, msg] = system(sprintf('python "%s" "%s" "%s" "%s"', fullfile(causa_root(), 'approach', 'replay', 'a9_replay_cli.py'), causa_subject(t.tape), fk, fo));
            if st ~= 0, error('a9:replay', 'a9_replay_cli.py failed: %s', msg); end
            o = jsondecode(fileread(fo)); v = o.value; nrep = nrep + 1;
        else
            v = p3_measure(p3_revise(sc, Re, kk), t.element, t.kind); nprop = nprop + 1;
        end
    end

    function P = plan(rec, t_, kup, Re_)
        fr = fullfile(tmp, 'rec.json'); fq = fullfile(tmp, 'task.json'); fk = fullfile(tmp, 'kup.json'); fo = fullfile(tmp, 'out.json');
        wr(fr, jsonencode(rec, 'ConvertInfAndNaN', true)); wr(fq, jsonencode(t_));
        m = struct(); for j = 1:numel(Re_), m.(matlab.lang.makeValidName(Re_{j})) = kup(j); end
        names = cellfun(@matlab.lang.makeValidName, Re_, 'UniformOutput', false);
        assert(isequal(names, Re_), 'a9: source names are not valid MATLAB names');
        wr(fk, jsonencode(m));
        [st, msg] = system(sprintf('python "%s" "%s" "%s" "%s" "%s"', py, fr, fq, fk, fo));
        if st ~= 0, error('a9:plan', 'a9_plan_base.py failed: %s', msg); end
        P = jsondecode(fileread(fo));
        if ~isfield(P, 'candidate'), P.candidate = ''; end
        if ~isfield(P, 'gap'), P.gap = NaN; end
        if ~isfield(P, 'rhat_cert'), P.rhat_cert = NaN; end
    end
end

function k = kvec(s, Re)
    k = cellfun(@(n) s.(n), Re);
end

function [dc, dl] = centres(a, b)
%CENTRES  largest relative difference of the source centres and of the relations' input centres.
    rel = @(x, y) max([0, abs(x(:) - y(:))' ./ max(abs(x(:)'), realmin)]);
    dc = rel([a.sources.c], [b.sources.c]);
    dl = 0;
    if isfield(a, 'lambda_split')
        for j = 1:numel(a.lambda_split)
            x = a.lambda_split(j); y = b.lambda_split(strcmp({b.lambda_split.owner}, x.owner));
            dl = max(dl, rel(x.centre, y.centre));
        end
    end
end

function wr(fn, s)
    f = fopen(fn, 'w'); fprintf(f, '%s', s); fclose(f);
end

function app(fn, rec)
    f = fopen(fn, 'a'); fprintf(f, '%s\n', jsonencode(rec, 'ConvertInfAndNaN', true)); fclose(f);
end
