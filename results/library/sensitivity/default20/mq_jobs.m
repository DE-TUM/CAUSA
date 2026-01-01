function mq_jobs(causaRoot, jobsFile, outFile)
%MQ_JOBS  Renewed propagation jobs for the full run (CAUSA mmscore.state.taylorRemainder, order 1, bnb, tau 1e-12).
%   job.kind 'eval'    : r = sum|coef| + half-width(remainder) on the box [lo, hi]
%   job.kind 'ordered' : ordered revision; sources in job.order (by contribution); each source in turn is
%                        shrunk (k in [kmin, 1], bisection, 40 steps) until r <= eps, re-propagating every step
    cd(causaRoot); run(fullfile(causaRoot, 'startup.m'));
    J = jsondecode(fileread(jobsFile));
    fid = fopen(outFile, 'w');
    fprintf(fid, 'job,kind,status,r,k,n_prop\n');
    for i = 1:numel(J)
        if iscell(J), j = J{i}; else, j = J(i); end
        names = reshape(cellstr(j.in_safe), 1, []);
        c = (j.lo(:) + j.hi(:)) / 2; hw = (j.hi(:) - j.lo(:)) / 2;
        if strcmp(j.kind, 'eval')
            [r, st] = rr(j.rhs, names, [j.lo(:), j.hi(:)]);
            fprintf(fid, '%d,eval,%s,%.17g,,1\n', j.job, st, r);
        else
            k = ones(numel(c), 1); np = 0; st = 'ok';
            [r, st] = rr(j.rhs, names, [c - k .* hw, c + k .* hw]); np = np + 1;
            for o = reshape(j.order, 1, [])
                if r <= j.eps, break; end
                k(o) = j.kmin(o);
                [rmin, st] = rr(j.rhs, names, [c - k .* hw, c + k .* hw]); np = np + 1;
                if rmin > j.eps, r = rmin; continue; end
                a = j.kmin(o); b = 1;                     % largest k(o) with r <= eps
                for it = 1:40
                    m = (a + b) / 2; k(o) = m;
                    [rm, ~] = rr(j.rhs, names, [c - k .* hw, c + k .* hw]); np = np + 1;
                    if rm <= j.eps, a = m; else, b = m; end
                end
                k(o) = a; [r, st] = rr(j.rhs, names, [c - k .* hw, c + k .* hw]); np = np + 1;
                break
            end
            fprintf(fid, '%d,ordered,%s,%.17g,%s,%d\n', j.job, st, r, strjoin(arrayfun(@(v) sprintf('%.17g', v), k', 'UniformOutput', false), ';'), np);
        end
    end
    fclose(fid);
    fprintf('mq_jobs: %d jobs done\n', numel(J));
end

function [r, st] = rr(rhs, names, H)
    E = struct('inputs', 1:numel(names), 'rhs_safe', rhs, 'ws', struct(), 'opt_method', 'bnb', 'in_safe', {names});
    try
        [tm, why] = mmscore.state.taylorRemainder(E, H, names, [], 1e-12);
        if isempty(why), st = 'ok'; else, st = why; end
        r = sum(abs(tm.coef)) + (tm.rem_raw(2) - tm.rem_raw(1)) / 2;
    catch ME
        r = NaN; st = ['error: ' strrep(ME.message, ',', ';')];
    end
end
