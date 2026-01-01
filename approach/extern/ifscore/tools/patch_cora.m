function patched = patch_cora(coraPath)
% PATCH_CORA - idempotent R2025a compatibility fix for CORA v2025.2.0.
%
%   patched = patch_cora(coraPath)
%
% Upstream CORA v2025.2.0 ships a fallback in
%   global/functions/matlab/converter/CORAlinprog.m
% that builds  optimoptions('linprog','Algorithm','dual-simplex-legacy',...)
% whenever the primary LP solve returns a marginal exitflag. MATLAB R2025a
% REMOVED the 'dual-simplex-legacy' algorithm (valid values are
% 'dual-simplex-highs', 'interior-point-legacy', 'interior-point'), so that
% fallback throws and deterministically crashes any support/LP-heavy producer
% (eval_rq1b, eval_nary_rq1, eval_rank, eval_tiers, ...).
%
% This replaces the single offending algorithm string with 'dual-simplex-highs'
% (the R2024a+ replacement for the legacy dual-simplex), which is exactly the
% fallback CORA intends. The edit is:
%
%     - Algorithm','dual-simplex-legacy'
%     + Algorithm','dual-simplex-highs'
%
% touching ONLY that optimoptions call (the surrounding 'dual-simplex' /
% 'dual-simplex-highs' lines and comments are left intact). Byte-exact except
% for the replaced substring; line endings preserved. Idempotent: a no-op (and
% returns false) if the string is already absent (e.g. already patched).
%
% Returns true iff a change was written. Errors only if CORAlinprog.m is
% present but unreadable/unwritable.

patched = false;
f = fullfile(coraPath, 'global', 'functions', 'matlab', 'converter', 'CORAlinprog.m');
if ~isfile(f)
    return;   % not a CORA converter tree we recognise; nothing to patch
end

% Byte-level find/replace: no char conversion, so line endings (LF or CRLF)
% and every other byte are preserved exactly except the replaced substring.
needle = uint8('Algorithm'',''dual-simplex-legacy''');
repl   = uint8('Algorithm'',''dual-simplex-highs''');

fid = fopen(f, 'r');
if fid < 0, error('mms:patch_cora', 'cannot read %s', f); end
raw = fread(fid, inf, '*uint8')'; fclose(fid);

idx = strfind(raw, needle);
if isempty(idx)
    return;                            % already patched (or upstream changed)
end
if numel(idx) ~= 1
    error('mms:patch_cora', ...
        'expected exactly 1 occurrence of the legacy-algorithm call in %s, found %d - refusing to patch blindly', f, numel(idx));
end

out = [raw(1:idx-1), repl, raw(idx+numel(needle):end)];
fid = fopen(f, 'w');                   % 'w' = binary on all platforms
if fid < 0, error('mms:patch_cora', 'cannot write %s', f); end
fwrite(fid, out, 'uint8'); fclose(fid);
patched = true;
end
