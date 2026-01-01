function mq_attr(causaRoot, tasksFile, outFile)
%MQ_ATTR  Attribution for the LibraryCorpus quantities with the paper's treatment: CAUSA's
%   mmscore.state.taylorRemainder (CORA taylm, order 1, 'bnb', tolerance realmin, tau 1e-12 as in
%   mmscore.state.compute). Per task and per run (full, std): the degree-1 coefficients (a(s) = |coef|, the
%   half-width contribution of source s) and the raw remainder interval (a(lambda) = its half-width).
    cd(causaRoot); run(fullfile(causaRoot, 'startup.m'));
    T = jsondecode(fileread(tasksFile));
    fid = fopen(outFile, 'w');
    fprintf(fid, 'id,run,status,g_c,coef,rem_lo,rem_hi\n');
    for i = 1:numel(T)
        if iscell(T), t = T{i}; else, t = T(i); end     % jsondecode gives a cell array for ragged tasks
        for rn = {'full', 'std'}
            if strcmp(rn{1}, 'full'), H = [t.lo(:), t.hi(:)]; else, H = [t.lo_std(:), t.hi_std(:)]; end
            E = struct('inputs', 1:numel(t.in_safe), 'rhs_safe', t.rhs, 'ws', struct(), 'opt_method', 'bnb');
            E.in_safe = reshape(cellstr(t.in_safe), 1, []);
            try
                [tm, why] = mmscore.state.taylorRemainder(E, H, E.in_safe, [], 1e-12);
            catch ME
                tm = struct('g_c', NaN, 'coef', NaN(1, numel(E.in_safe)), 'rem_raw', [NaN NaN]); why = ['error: ' ME.message];
            end
            if isempty(why), st = 'ok'; else, st = strrep(why, ',', ';'); end
            fprintf(fid, '%d,%s,%s,%.17g,%s,%.17g,%.17g\n', t.id, rn{1}, st, tm.g_c, ...
                strjoin(arrayfun(@(v) sprintf('%.17g', v), tm.coef, 'UniformOutput', false), ';'), tm.rem_raw(1), tm.rem_raw(2));
        end
    end
    fclose(fid);
    fprintf('mq_attr: %d tasks done\n', numel(T));
end
