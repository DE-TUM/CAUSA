function r = causa_root()
%CAUSA_ROOT  The CAUSA replication package root: the folder that holds the file CAUSA_ROOT.
%   This file lives at <root>/eval/common/causa_root.m.
    r = fileparts(fileparts(fileparts(mfilename('fullpath'))));
    if ~isfile(fullfile(r, 'CAUSA_ROOT'))
        error('causa:root', 'CAUSA_ROOT marker not found at %s', r);
    end
end
