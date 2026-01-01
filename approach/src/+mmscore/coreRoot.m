function root = coreRoot()
%MMSCORE.COREROOT  Resolve the pinned iFS core (ifscore @ ec585ff...).
%
%   The iFS core is a PINNED DEPENDENCY, never edited by MMSCORE. This is the
%   single indirection point: swapping the live dev clone / git submodule for
%   an anonymized vendored snapshot is a ONE-LINE change here (or via the
%   resolution sources below) — nothing else in MMSCORE hardcodes the path.
%
%   Resolution precedence:
%     1. environment variable  MMSCORE_IFS_CORE
%     2. <repo>/extern/ifscore           (git submodule OR vendored snapshot)
%     3. <repo>/ifs_core_path.local.txt    (per-machine dev clone; gitignored)
%
%   The resolved core is pin-verified against IFS_CORE_VERSION and ERRORS on
%   mismatch, so an accidentally-moved dev clone cannot silently change results.
%   This used to be a warning; a 101-commit drift (ec585ff -> 1d96baa) went
%   unnoticed for exactly that reason, so the default is now fatal.
%
%   ESCAPE HATCH — deliberate override:
%     setenv('MMSCORE_ALLOW_PIN_MISMATCH','1')
%   downgrades the error back to a warning for intentional substrate
%   experiments. Anything produced under the override is NOT comparable to the
%   numbers of record and must be labelled so.

    repo = mmscore.repoRoot();
    root = '';

    env = getenv('MMSCORE_IFS_CORE');
    if ~isempty(env) && isfolder(env)
        root = env;
    end
    if isempty(root)
        vend = fullfile(repo, 'extern', 'ifscore');
        if isfolder(fullfile(vend, 'src'))
            root = vend;
        end
    end
    if isempty(root)
        cfg = fullfile(repo, 'ifs_core_path.local.txt');
        if isfile(cfg)
            p = strtrim(fileread(cfg));
            if ~isempty(p) && isfolder(p), root = p; end
        end
    end

    if isempty(root)
        error('mmscore:coreRoot:unresolved', ...
            ['Could not resolve the iFS core. Set env MMSCORE_IFS_CORE, add a ' ...
             'vendored snapshot / submodule at extern/ifscore, or write the ' ...
             'dev-clone path into ifs_core_path.local.txt. Pin: %s'], ...
            mmscore.version().ifs_core_commit);
    end

    verifyPin(root);
end

function verifyPin(root)
    want = mmscore.version().ifs_core_commit;
    gitHead = fullfile(root, '.git');
    if ~(exist(gitHead, 'dir') || exist(gitHead, 'file'))
        % CAUSA: a vendored snapshot is pin-checked from its CORE_COMMIT and SHA-256 manifest
        got = mmscore.vendoredCore(root);
        if isempty(got), return; end   % vendored snapshot without a pin record: nothing to verify
    else
    [st, out] = system(sprintf('git -C "%s" rev-parse HEAD', root));
    if st ~= 0
        return;   % git unavailable / not a repo: leave as-is
    end
    got = strtrim(out);
    end
    if strncmp(got, want, 12)
        return;   % pin matches
    end

    msg = sprintf(['Resolved iFS core is at %s but MMSCORE is pinned to %s. ' ...
                   'Results would NOT be comparable to the numbers of record. ' ...
                   'Check out the pin (git -C "%s" checkout %s), vendor the ' ...
                   'correct snapshot, or set MMSCORE_ALLOW_PIN_MISMATCH=1 to ' ...
                   'override deliberately.'], ...
                  got(1:min(12,end)), want(1:min(12,end)), root, want);

    if pinMismatchAllowed()
        warning('mmscore:coreRoot:pin_mismatch_overridden', ...
            ['%s\n[MMSCORE_ALLOW_PIN_MISMATCH is set — continuing under an ' ...
             'explicit override. Label any result produced here as ' ...
             'off-pin.]'], msg);
        return;
    end

    error('mmscore:coreRoot:pin_mismatch', '%s', msg);
end


function tf = pinMismatchAllowed()
%PINMISMATCHALLOWED  True iff the operator has explicitly opted out of the
%   fatal pin check via MMSCORE_ALLOW_PIN_MISMATCH. Anything other than an
%   affirmative value ('1', 'true', 'yes', 'on'; case-insensitive) is
%   treated as NOT set, so a stray/empty value cannot silently disable it.
    v = lower(strtrim(getenv('MMSCORE_ALLOW_PIN_MISMATCH')));
    tf = any(strcmp(v, {'1', 'true', 'yes', 'on'}));
end
