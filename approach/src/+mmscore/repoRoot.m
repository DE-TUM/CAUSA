function root = repoRoot()
%MMSCORE.REPOROOT  Absolute path of the MMSCORE repository root.
%   coreRoot.m lives at <repo>/src/+mmscore/repoRoot.m -> up three levels.
    here = fileparts(mfilename('fullpath'));   % <repo>/src/+mmscore
    root = fileparts(fileparts(here));         % <repo>
end
