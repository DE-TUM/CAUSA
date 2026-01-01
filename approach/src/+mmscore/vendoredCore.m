function commit = vendoredCore(root)
%MMSCORE.VENDOREDCORE  Pin of a vendored iFS core snapshot (CAUSA replication package).
%   A vendored copy has no git metadata of its own. It carries CORE_COMMIT (the commit it was copied
%   from) and CORE_MANIFEST.sha256 (SHA-256 of every file at import). Every listed file is hashed and
%   compared; any missing or changed file is an error (mmscore:coreRoot:vendored_manifest), so the
%   returned commit holds for the files actually on disk. Returns '' when ROOT is not a vendored
%   snapshot. The result is cached per ROOT for the session.
    persistent cache
    if isempty(cache), cache = containers.Map(); end
    commit = '';
    cf = fullfile(root, 'CORE_COMMIT'); mf = fullfile(root, 'CORE_MANIFEST.sha256');
    if ~isfile(cf) || ~isfile(mf), return; end
    if isKey(cache, root), commit = cache(root); return; end
    lines = splitlines(strtrim(fileread(mf)));
    md = java.security.MessageDigest.getInstance('SHA-256');
    for i = 1:numel(lines)
        want = lines{i}(1:64); rel = lines{i}(67:end);
        p = fullfile(root, strrep(rel, '/', filesep));
        if ~isfile(p)
            error('mmscore:coreRoot:vendored_manifest', 'vendored core: %s is missing', rel);
        end
        f = fopen(p, 'r'); b = fread(f, Inf, '*uint8'); fclose(f);
        got = sha(md, b);
        if ~strcmp(got, want) && any(b == 13)
            % the core's own .gitattributes (text=auto) lets a checkout write CRLF; the manifest holds
            % the committed (LF) bytes, so compare once more with CRLF -> LF. Any other change still fails.
            k = find(b(1:end-1) == 13 & b(2:end) == 10);
            b(k) = [];
            got = sha(md, b);
        end
        if ~strcmp(got, want)
            error('mmscore:coreRoot:vendored_manifest', 'vendored core: %s differs from its manifest', rel);
        end
    end
    commit = strtrim(fileread(cf));
    cache(root) = commit;
end

function s = sha(md, b)
    md.reset();
    if isempty(b), d = md.digest(); else, d = md.digest(b); end   % an empty file reaches Java as null
    h = typecast(d, 'uint8');
    s = lower(reshape(dec2hex(h, 2)', 1, []));
end
