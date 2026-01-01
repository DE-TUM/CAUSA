function core = loadCore()
%MMSCORE.LOADCORE  Put the pinned iFS core (+mms) and CORA on the MATLAB path.
%   Resolves + pin-verifies the core (mmscore.coreRoot), points the core's
%   fetch_cora at the resolved CORA (mmscore.coraRoot), and loads both. Never
%   edits the core; only addpath.
    core = mmscore.coreRoot();
    setenv('MMS_CORA_PATH', mmscore.coraRoot());
    addpath(fullfile(core, 'src'));      % +mms package
    addpath(fullfile(core, 'tools'));    % fetch_cora
    fetch_cora();                        % verifies CORA v2025.2.0, addpath(genpath(cora))
end
