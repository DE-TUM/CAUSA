function v = version()
%MMSCORE.VERSION  Pinned dependency versions (single source of truth).
    v = struct();
    v.mmscore              = '0.1.0-phase1';
    v.ifs_core_remote     = '<anonymized-repository>/ifscore.git';
    v.ifs_core_branch     = 'main';
    % Re-pinned 2026-09-26 from earlier-core-pin.
    % Across those 91 commits exactly ONE file under src/ changed:
    % +mms/+decide/support.m, which now RAISES when CORA's supportFunc returns
    % a non-scalar instead of letting the empty result propagate. No signature,
    % name or class moved, and no value changes where the LP succeeds, so no
    % MMSCORE call site needed adapting.
    v.ifs_core_commit     = '84262bf68497d7f5baedadb29583777ba3ac6b1b36ba4c36b7903edf11aed764';
    v.cora                = 'CORA v2025.2.0';
    v.seams_results_of_record = 'ac05b36';   % SEAMS main tip (source-to-port-from)
end
