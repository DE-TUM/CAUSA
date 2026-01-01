function p = rootPath()
% ROOTPATH - repository root resolved relative to this file (design rule 8:
% no absolute paths anywhere).

p = fileparts(fileparts(fileparts(fileparts(mfilename('fullpath')))));
end
