function ra_defrec_export(dumpMat, outDir)
%RA_DEFREC_EXPORT  Post-propagation definedness record per v2 domain, for the
%   confirmation gate (ra_confirm). Reads ALREADY COMPUTED propagation values
%   from an inv_dump file (fix-equation-writeback, OD2 code: inv_postOD2.mat);
%   runs no propagation and no LP.
%   One JSON per domain: <outDir>/<domain>.json with, per scenario symbol,
%     r_e      value (null if undefined) and r_reason (reason code if undefined)
%     rho      value (null if undefined) and rho_reason
%     a        {source: value or null} for every source delivered_extent lists,
%              and a_reason {source: reason} for the undefined ones
%   A source NOT listed for a defined r_e does not reach the element:
%   a_e(s) = 0, defined (OD2 fact F2). ra_confirm applies that rule.
%   Reason codes: not_a_symbol, non_numeric, nonaffine_path, infeasible_set,
%   solver_failed, r_e_undefined, empty_retained, rho_undefined,
%   contribution_undefined.
    if exist(outDir, 'dir') ~= 7, mkdir(outDir); end
    S = load(dumpMat); D = S.D;
    for s = 1:numel(D)
        if ~startsWith(D(s).subject, 'v2/'), continue; end
        dom = extractAfter(D(s).subject, 'v2/');
        q = D(s).q; rec = struct();
        for k = 1:numel(q)
            e = struct('r_e', [], 'r_reason', '', 'rho', [], 'rho_reason', '', ...
                       'a', struct(), 'a_reason', struct());
            mode = ''; st = 'ok';
            if isfield(q(k).dinfo, 'mode'), mode = q(k).dinfo.mode; end
            if isfield(q(k).dinfo, 'status'), st = q(k).dinfo.status; end
            if isnan(q(k).r_e)
                e.r_reason = reason_of(st, mode, 'r_e_undefined');
            else
                e.r_e = q(k).r_e;
            end
            if isnan(q(k).rho_t)
                if strcmp(q(k).status, 'empty'), e.rho_reason = 'empty_retained';
                else, e.rho_reason = 'rho_undefined'; end
            else
                e.rho = q(k).rho_t;
            end
            for j = 1:numel(q(k).per)
                src = matlab.lang.makeValidName(q(k).per(j).source);
                v = q(k).per(j).contribution;
                if isnan(v)
                    e.a.(src) = [];
                    e.a_reason.(src) = reason_of('ok', mode, 'contribution_undefined');
                else
                    e.a.(src) = v;
                end
            end
            rec.(matlab.lang.makeValidName(q(k).sym)) = e;
        end
        fid = fopen(fullfile(outDir, [dom '.json']), 'w');
        fwrite(fid, jsonencode(struct('domain', dom, 'source_dump', dumpMat, 'elements', rec)));
        fclose(fid);
        fprintf('defrec %s: %d elements\n', dom, numel(q));
    end
end

function r = reason_of(st, mode, dflt)
    if any(strcmp(st, {'not_a_symbol', 'non_numeric'})), r = st; return; end
    switch mode
        case 'undefined_nonaffine_path',  r = 'nonaffine_path';
        case 'undefined_infeasible_set',  r = 'infeasible_set';
        case 'undefined_solver_failure',  r = 'solver_failed';
        otherwise,                        r = dflt;
    end
end
