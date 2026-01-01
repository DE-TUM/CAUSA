function flag_census(outFile, dataRoot)
%FLAG_CENSUS  Per v2 domain: every equation whose affinity comes from the declared
%   operator but whose text is nonlinear (affine_declared_over_nonlinear) or unparseable
%   (expression_text_unclassified), with the number of binary relations (slots) it
%   groups. For the paper count (user, 2026-10-01).
    R = causa_root();
    if nargin < 2 || isempty(dataRoot), dataRoot = fullfile(R, 'subjects', 'corpus', 'data'); end   % v2.1: an extracted corpus
    f = fopen(outFile, 'w');
    mmscore.runProvenance(f);                        % form-H stamp
    fprintf(f, 'domain,equation_key,n_relations,flag\n');
    doms = mmscore.io.corpus();
    for i = 1:numel(doms)
        d = doms(i); jp = fullfile(dataRoot, 'CPS-MMS-dataset', d.json_file);
        if exist(jp, 'file') ~= 2, continue; end
        S = mmscore.state.compute(load_mms_scenario(jp, d.scenario_id));
        for q = 1:numel(S.eqs)
            E = S.eqs(q);
            if ~isfield(E, 'flag') || isempty(E.flag), continue; end
            fprintf(f, '%s,"%s",%d,%s\n', d.name, strrep(E.key, '"', ''''), numel(E.inputs), E.flag);
        end
    end
    fclose(f);
end
