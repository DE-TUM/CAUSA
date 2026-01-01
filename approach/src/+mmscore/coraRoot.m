function p = coraRoot()
%MMSCORE.CORAROOT  Resolve the CORA install (must report the pinned version).
%   Precedence: env MMS_CORA_PATH -> <repo>/cora_path.local.txt (gitignored).
    p = getenv('MMS_CORA_PATH');
    if ~isempty(p) && isfolder(p), return; end
    cfg = fullfile(mmscore.repoRoot(), 'cora_path.local.txt');
    if isfile(cfg)
        q = strtrim(fileread(cfg));
        if ~isempty(q) && isfolder(q), p = q; return; end
    end
    error('mmscore:coraRoot:unresolved', ...
        ['CORA not resolved. Set env MMS_CORA_PATH or write the install path ' ...
         'into cora_path.local.txt. Required: %s'], mmscore.version().cora);
end
