function a12_msl_subjects(mslDir, outFile)
%A12_MSL_SUBJECTS  A12 task 4: counts for the 11 MSL example systems of Part A (the systems of the 74
%   strict elements in MSLDIR/rq3_spec/rq3_soundness.csv), for Table "Evaluation subjects".
%   Definitions as in tables/t1_subjects.tex (models/elements/relations from the scenario JSONs):
%     models     numel(models) of the scenario
%     elements   elements over all models
%     relations  numel(consistency_relations), rule edges included (asserted equal to the loaded count)
%     sources    root sources with nonzero declared tolerance: elements with a declared set whose
%                generator matrix (load_mms_scenario .uncertainties.Z) is nonzero and that are the target
%                of no physical relation (operator not <= / >=); counted once per symbol
%   Run with the analysis code at tag icsa2027-eval-a9 on the path. Writes OUTFILE (first line:
%   mmscore.runProvenance), one row per system and a total row.
    sound = readtable(fullfile(mslDir, 'rq3_spec', 'rq3_soundness.csv'), 'TextType', 'char', 'Delimiter', ',');
    sound = sound(lower(string(sound.in_strict_set)) == "true", :);
    systems = unique(cellstr(sound.folder), 'stable');
    f = fopen(outFile, 'w'); mmscore.runProvenance(f);
    fprintf(f, 'system,models,elements,relations,physical_relations,root_sources_nonzero\n');
    tot = zeros(1, 5);
    for s = 1:numel(systems)
        js = fullfile(mslDir, 'scenarios', [systems{s} '_mms.json']);   % CAUSA: subjects/msl/scenarios
        raw = jsondecode(fileread(js)); if iscell(raw), raw = raw{1}; end
        sc = load_mms_scenario(js, raw(1).scenario_id);
        M = raw(1).models; if isstruct(M), M = num2cell(M); end
        nel = sum(cellfun(@(m) numel(m.elements), M));
        rel = sc.relations;
        isrule = ismember({rel.operator}, {'<=', '>='});
        tgt = unique({rel(~isrule).target_symbol});
        U = sc.uncertainties;
        src = {};
        for i = 1:numel(U)
            if isempty(U(i).Z) || ~isa(U(i).Z, 'conZonotope'), continue; end
            G = U(i).Z.G;
            if ~isempty(G) && any(G(:) ~= 0) && ~ismember(U(i).symbol, tgt), src{end + 1} = U(i).symbol; end %#ok<AGROW>
        end
        CR = raw(1).consistency_relations; if isstruct(CR), CR = num2cell(CR); end
        assert(numel(CR) == numel(rel), '%s: %d relations in the JSON, %d loaded', systems{s}, numel(CR), numel(rel));
        v = [numel(M), nel, numel(CR), nnz(~isrule), numel(unique(src))];
        tot = tot + v;
        fprintf(f, '%s,%d,%d,%d,%d,%d\n', systems{s}, v);
    end
    fprintf(f, 'total (%d systems),%d,%d,%d,%d,%d\n', numel(systems), tot);
    fclose(f);
end
