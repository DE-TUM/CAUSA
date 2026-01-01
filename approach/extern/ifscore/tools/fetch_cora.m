function coraPath = fetch_cora()
% FETCH_CORA - locate CORA v2025.2.0 (design rule 9). A locally installed
% CORA is a REQUIREMENT of this repo; the checksum-verified download exists
% for CI/cluster environments without one.
%
% Resolution order:
%   1. Environment variable MMS_CORA_PATH.
%   2. tools/cora_path.local.txt: one line, absolute path of the local CORA
%      install. Gitignored (no absolute paths in tracked files, rule 8).
%   3. external/CORA below the repo root (a previous fetch).
%   4. Download the pinned release archive, verify SHA-256, unpack to
%      external/CORA (gitignored; CORA is fetched, never vendored).
% Every path is accepted only after CORAVERSION() reports exactly
% 'CORA v2025.2.0'. Every resolved install is then passed through
% patch_cora() (idempotent) which applies the R2025a compatibility fix
% (CORAlinprog's 'dual-simplex-legacy' fallback -> 'dual-simplex-highs';
% MATLAB R2025a removed the legacy algorithm). A fresh clone + fetch_cora()
% therefore yields an R2025a-working CORA with no hand-editing.
%
% Errors:
%   mms:checksum_mismatch  - downloaded archive hash differs from the pin
%   mms:cora_version       - located CORA is not v2025.2.0
%
% Syntax:
%   coraPath = fetch_cora()

% Pinned release archive (GitHub tag archive; no uploaded release assets
% exist for this tag). SHA-256 pinned 2026-08-05 from a verified download.
% If GitHub ever regenerates the archive differently, this fails loudly with
% mms:checksum_mismatch - by design; re-verify before re-pinning.
CORA_URL    = 'https://github.com/TUMcps/CORA/archive/refs/tags/v2025.2.0.zip';
CORA_SHA256 = 'c2d98ee123ea7eef2c0d8ad884d28a6359cd4e50362c556af58ce011bed6737f';
WANT        = 'CORA v2025.2.0';

toolsDir = fileparts(mfilename('fullpath'));
repoRoot = fileparts(toolsDir);
extDir   = fullfile(repoRoot, 'external');

% --- 1) explicit override -------------------------------------------------
override = getenv('MMS_CORA_PATH');
if ~isempty(override)
    coraPath = override;
    verifyVersion(coraPath, WANT);
    patch_cora(coraPath);   % idempotent R2025a fix (dual-simplex-legacy -> -highs)
    addpath(genpath(coraPath));
    return;
end

% --- 2) local install configured per machine ------------------------------
localCfg = fullfile(toolsDir, 'cora_path.local.txt');
if isfile(localCfg)
    coraPath = strtrim(fileread(localCfg));
    verifyVersion(coraPath, WANT);
    patch_cora(coraPath);   % idempotent R2025a fix (dual-simplex-legacy -> -highs)
    addpath(genpath(coraPath));
    return;
end

% --- 3) previously fetched copy ------------------------------------------
coraPath = fullfile(extDir, 'CORA');
if isfolder(coraPath)
    verifyVersion(coraPath, WANT);
    patch_cora(coraPath);   % idempotent R2025a fix (dual-simplex-legacy -> -highs)
    addpath(genpath(coraPath));
    return;
end

% --- 4) download + checksum ----------------------------------------------
if ~isfolder(extDir), mkdir(extDir); end
zipFile = fullfile(extDir, 'cora_v2025.2.0.zip');
websave(zipFile, CORA_URL);

got = hashFileSha256(zipFile);
if ~strcmpi(got, CORA_SHA256)
    delete(zipFile);
    error('mms:checksum_mismatch', ...
        'CORA archive SHA-256 mismatch: expected %s, got %s.', CORA_SHA256, got);
end

unzip(zipFile, extDir);
% GitHub tag archives unpack as CORA-2025.2.0/
unpacked = fullfile(extDir, 'CORA-2025.2.0');
movefile(unpacked, coraPath);
delete(zipFile);

verifyVersion(coraPath, WANT);
addpath(genpath(coraPath));
end

function verifyVersion(coraPath, want)
verFile = fullfile(coraPath, 'global', 'macros', 'CORAVERSION.m');
if ~isfile(verFile)
    error('mms:cora_version', 'No CORAVERSION.m under %s.', coraPath);
end
txt = fileread(verFile);
tok = regexp(txt, 'version\s*=\s*''([^'']+)''', 'tokens', 'once');
if isempty(tok) || ~strcmp(tok{1}, want)
    error('mms:cora_version', ...
        'CORA at %s reports "%s"; %s required exactly.', ...
        coraPath, strjoin([tok, {'<unknown>'}], ''), want);
end
end

function h = hashFileSha256(file)
md = java.security.MessageDigest.getInstance('SHA-256');
fid = fopen(file, 'r');
cleaner = onCleanup(@() fclose(fid));
while true
    buf = fread(fid, 2^20, '*uint8');
    if isempty(buf), break; end
    md.update(buf);
end
h = lower(reshape(dec2hex(typecast(md.digest(), 'uint8'))', 1, []));
end
