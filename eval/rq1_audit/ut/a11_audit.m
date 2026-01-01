function a11_audit(outDir, auditInput, name)
%A11_AUDIT  A11 step 1, audit only: ra_audit(ra_load_arch(AUDITINPUT)); writes OUTDIR/<NAME>.csv
%   (ra_write_csv) and OUTDIR/<NAME>_groups.json (R.groups as returned, with mmscore.runProvenance).
    R = mmscore.repoRoot();
    addpath(fullfile(R, 'audit'));   % CAUSA: approach/audit
    if ~exist(outDir, 'dir'), mkdir(outDir); end
    RA = ra_audit(ra_load_arch(auditInput));
    % scenario label: the input's own id (convert_scenario writes the scenario/subject label there); the
    % UncertainTree input written by a11_audit_input.py carries 'a11_utree_cps4'
    in = jsondecode(fileread(auditInput));
    if isfield(in, 'id') && ~isempty(in.id), label = char(in.id); else, label = name; end
    ra_write_csv(struct('run', 'a11', 'scenario', label, 'R', RA), fullfile(outDir, [name '.csv']));
    f = fopen(fullfile(outDir, [name '_groups.json']), 'w');
    fprintf(f, '%s\n', jsonencode(struct('provenance', mmscore.runProvenance(), 'groups', RA.groups), 'PrettyPrint', true));
    fclose(f);
    fprintf('A11 audit %s: %d rules\n', name, numel(RA.rules));
end
