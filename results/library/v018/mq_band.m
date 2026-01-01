function mq_band(causaRoot, jobsFile, outFile)
%MQ_BAND  Greedy largest band for a group of rules, as the corpus arm (p3_batch.m greedy()): sources in the given
%   order are removed (k = 0) cumulatively, every rule re-propagated (nonlinear: taylorRemainder; linear: sum a k);
%   the first removal that meets all rules is bisected (40 steps) on its factor f. cut = n_removed + (1 - f).
    cd(causaRoot); run(fullfile(causaRoot, 'startup.m'));
    J = jsondecode(fileread(jobsFile));
    fid = fopen(outFile, 'w');
    fprintf(fid, 'job,status,cut,k,n_prop\n');
    for i = 1:numel(J)
        if iscell(J), j = J{i}; else, j = J(i); end
        n = numel(j.order); k = ones(n, 1); np = 0; st = 'not_met'; cut = NaN;
        for o = 1:n
            k(j.order(o)) = 0;
            [okk, np] = allmet(j, k, np);
            if okk
                a = 0; b = 1;                                % largest f for the last source that still meets all
                for it = 1:40
                    m = (a + b) / 2; k(j.order(o)) = m;
                    [okm, np] = allmet(j, k, np);
                    if okm, a = m; else, b = m; end
                end
                k(j.order(o)) = a; [okf, np] = allmet(j, k, np);
                if okf, st = 'ok'; else, st = 'bisect_failed'; end
                cut = (o - 1) + (1 - a);
                break
            end
        end
        fprintf(fid, '%d,%s,%.17g,%s,%d\n', j.job, st, cut, strjoin(arrayfun(@(v) sprintf('%.17g', v), k', 'UniformOutput', false), ';'), np);
    end
    fclose(fid);
    fprintf('mq_band: %d jobs done\n', numel(J));
end

function [ok, np] = allmet(j, k, np)
    ok = true;
    R = j.rules; if ~iscell(R), R = num2cell(R); end
    for q = 1:numel(R)
        r = R{q}; idx = r.idx(:);
        if r.linear
            v = sum(r.a(:) .* k(idx));
        else
            c = (r.lo(:) + r.hi(:)) / 2; hw = (r.hi(:) - r.lo(:)) / 2; kk = k(idx);
            names = reshape(cellstr(r.in_safe), 1, []);
            E = struct('inputs', 1:numel(names), 'rhs_safe', r.rhs, 'ws', struct(), 'opt_method', 'bnb', 'in_safe', {names});
            [tm, why] = mmscore.state.taylorRemainder(E, [c - kk .* hw, c + kk .* hw], names, [], 1e-12);
            np = np + 1;
            if ~isempty(why), ok = false; return; end
            v = sum(abs(tm.coef)) + (tm.rem_raw(2) - tm.rem_raw(1)) / 2;
        end
        if v > r.eps, ok = false; return; end
    end
end
