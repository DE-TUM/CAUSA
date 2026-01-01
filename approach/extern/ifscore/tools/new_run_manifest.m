function manifestLine = new_run_manifest(runDir, cfg)
% NEW_RUN_MANIFEST - thin wrapper over mms.util.writeManifest (design rule 7).
% Every experiment run writes exactly one manifest line; no result without a
% manifest line. See API.md section 6.
%
% Syntax:
%   line = new_run_manifest(runDir, cfg)
%
% Implemented in Phase 4 alongside mms.util.writeManifest; kept as the stable
% script entry point for experiment drivers so downstream projects call
% tools/new_run_manifest rather than package internals.

manifestLine = mms.util.writeManifest(runDir, cfg);
end
