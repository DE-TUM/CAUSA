function ph_hinge_run(outFile)
%PH_HINGE_RUN  The module on the min/max fixtures (PH_hinge: interval-hull remainder)
%   and PH_affine_contradiction (affine only if the expression is affine). Records
%   each element's status, D and reason, the remainder records (for the Arb check),
%   and any warning.
    here = fileparts(mfilename('fullpath'));
    f = fopen(outFile, 'w');
    mmscore.runProvenance(f);                        % form-H stamp
    nlF = strrep(outFile, '.csv', '_nl.jsonl'); stamp_new(nlF);
    for name = {'PH_hinge', 'PH_affine_contradiction'}
        sc = load_mms_scenario(fullfile(here, [name{1} '.json']), name{1});
        lastwarn('');
        S = mmscore.state.compute(sc, struct('export_lp', true));
        [wm, wid] = lastwarn;
        for i = 1:numel(S.el)
            e = S.el(i);
            fprintf(f, '%s,%s,%s,%s,%s,%s,%d\n', name{1}, e.symbol, e.kind, e.D_status, mat2str(e.D, 17), ...
                strjoin(e.reasons, ';'), numel(e.lambda));
            if ~isempty(e.detail), fprintf(f, '#detail %s: %s\n', e.symbol, regexprep(e.detail, '[\r\n]', ' ')); end
            for t = e.lambda(:)'
                if ~strcmp(t.target, e.symbol), continue; end
                r = struct('label', name{1}, 'element', e.symbol, 'key', t.eq_key, 'expr_safe', t.expr_safe, ...
                    'in_safe', {t.in_safe}, 'inputs', {t.inputs}, 'hull', t.hull, 'centre', t.centre, 'g_c', t.g_c, ...
                    'coef', t.coef, 'grad', t.grad, 'rem_raw', t.rem_raw, 'rem', t.rem, 'shift', t.shift, ...
                    'factor', t.factor, 'tau', t.tau, 'method', t.method);
                g = fopen(nlF, 'a'); fprintf(g, '%s\n', jsonencode(r)); fclose(g);
            end
        end
        if ~isempty(wm), fprintf(f, '#warning %s: %s\n', wid, regexprep(wm, '[\r\n]', ' ')); end
    end
    fclose(f);
end
