%STARTUP  CAUSA replication package. Start MATLAB in this folder (the CAUSA root).
%   Puts the approach and the shared evaluation helpers on the path, then loads the iFS core vendored at
%   approach/extern/ifscore (pin-checked against its CORE_COMMIT and SHA-256 manifest) and CORA by
%   reference: CORA is located through the environment variable MMS_CORA_PATH or the file
%   approach/cora_path.local.txt, and the core's fetch_cora stops with mms:cora_version unless it is
%   CORA v2025.2.0. Each RQ runner adds its own eval/<rq>/<step>/ folder.
r = fileparts(mfilename('fullpath'));
addpath(genpath(fullfile(r, 'approach', 'src')));
addpath(fullfile(r, 'approach', 'audit'));
addpath(fullfile(r, 'approach', 'adjust'));
addpath(fullfile(r, 'approach', 'adjust', 'unreal'));
addpath(fullfile(r, 'eval', 'common'));
addpath(fullfile(r, 'eval', 'common', 'harness'));
mmscore.loadCore();
fprintf('CAUSA ready: root %s, core %s, %s\n', r, mmscore.version().ifs_core_commit(1:12), mmscore.version().cora);
clear r
