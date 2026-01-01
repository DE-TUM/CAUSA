function p = runProvenance(fid)
%MMSCORE.RUNPROVENANCE  Analysis commit and resolved core commit for one run.
%
%   p = mmscore.runProvenance()        -- struct, prints nothing
%   p = mmscore.runProvenance(fid)     -- also writes one line to FID
%
%   WHY BOTH COMMITS. A result is reproducible only if you know which
%   analysis code produced it AND which propagation core it ran against. The
%   two move independently: the core is pinned by commit and resolved at
%   runtime, so the pin DECLARED in mmscore.version and the pin ACTUALLY
%   RESOLVED can differ. They diverged once already -- a mid-audit run
%   silently used 1d97eeb instead of the pinned earlier-core-pin because the
%   environment variable carrying the path did not survive between shell
%   calls, and it was caught by reading the banner rather than by any check.
%
%   This returns the resolved core commit read from the checkout that is
%   actually on the path, not the declared one, and reports whether they
%   agree. A harness should write this line into every result file it
%   produces.
%
%   FIELDS
%     analysis_commit  short SHA of this repository
%     analysis_dirty   true if the working tree has uncommitted changes
%     core_path        the resolved iFS core directory
%     core_commit      short SHA actually checked out there
%     core_declared    the pin mmscore.version declares
%     pin_ok           core_commit matches core_declared
%     matlab           version string
%     timestamp        ISO-8601, local

    p = struct('analysis_commit', '', 'analysis_dirty', false, ...
               'core_path', '', 'core_commit', '', 'core_declared', '', ...
               'pin_ok', false, 'matlab', '', 'timestamp', '');

    p.timestamp = datestr(now, 'yyyy-mm-ddTHH:MM:SS');
    try, p.matlab = version; catch, end

    try
        p.analysis_commit = git_short(mmscore.repoRoot());
        [~, st] = system(sprintf('git -C "%s" status --porcelain', mmscore.repoRoot()));
        p.analysis_dirty = ~isempty(strtrim(st));
    catch
    end

    try
        p.core_path   = mmscore.coreRoot();
        p.core_commit = git_short(p.core_path);
        vc = mmscore.vendoredCore(p.core_path);   % CAUSA: vendored core, pin from CORE_COMMIT + manifest
        if ~isempty(vc), p.core_commit = vc(1:min(12, end)); end
    catch
    end

    try
        V = mmscore.version();
        if isfield(V, 'ifs_core_commit'), p.core_declared = V.ifs_core_commit(1:min(12, end)); end
    catch
    end

    p.pin_ok = ~isempty(p.core_commit) && ~isempty(p.core_declared) && ...
               strncmp(p.core_commit, p.core_declared, min(numel(p.core_commit), numel(p.core_declared)));

    if nargin >= 1 && ~isempty(fid)
        dirty = ''; if p.analysis_dirty, dirty = ' (DIRTY WORKING TREE)'; end
        warn  = ''; if ~p.pin_ok, warn = '  *** PIN MISMATCH ***'; end
        fprintf(fid, ['# provenance analysis=%s%s core=%s declared=%s pin_ok=%d%s ' ...
                      'matlab=%s at=%s\n'], ...
                p.analysis_commit, dirty, p.core_commit, p.core_declared, ...
                p.pin_ok, warn, p.matlab, p.timestamp);
    end
end


function sha = git_short(dir)
    sha = '';
    [rc, out] = system(sprintf('git -C "%s" rev-parse --short=12 HEAD', dir));
    if rc == 0, sha = strtrim(out); end
end
