function ph_flags(outFile)
%PH_FLAGS  Item 4 (user, 2026-10-02): the element flags of PH_affine_contradiction
%   (expected: q flagged affine_declared_over_nonlinear; z rejected; u, y unflagged), read
%   from the module's result struct. Stamped (form H).
    here = fileparts(mfilename('fullpath'));
    sc = load_mms_scenario(fullfile(here, 'PH_affine_contradiction.json'), 'PH_affine_contradiction');
    S = mmscore.state.compute(sc);
    f = fopen(outFile, 'w'); mmscore.runProvenance(f);
    fprintf(f, 'element,D_status,reasons,flags\n');
    for i = 1:numel(S.el)
        e = S.el(i);
        fprintf(f, '%s,%s,%s,"%s"\n', e.symbol, e.D_status, strjoin(e.reasons, ';'), strjoin(e.flags, ';'));
    end
    fclose(f);
end
