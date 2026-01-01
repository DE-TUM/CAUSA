function ok = verify_reproduction(manifestPath, mode)
% VERIFY_REPRODUCTION - check that the committed results still match a locked
% manifest. Intended for CI and for a post-clone sanity check.
%
%   ok = verify_reproduction()                     % newest manifest, 'correctness'
%   ok = verify_reproduction(manifestPath)         % a specific manifest
%   ok = verify_reproduction(manifestPath, mode)   % 'correctness' | 'all'
%
% mode 'correctness' (default) verifies only the artifacts whose content is
% deterministic across runs: verdict/exactness/census tables and the
% correctness columns of the RQ4 tables. Wall-clock timing tables, the Z3
% timing CSV, figures and the run manifests themselves are EXPECTED to differ
% between runs and are skipped - checking them would produce false alarms.
%
% mode 'all' verifies every artifact listed (useful directly after a run, on
% the same machine, to confirm nothing was touched afterwards).
%
% Exit semantics for CI: prints a PASS/FAIL summary and returns a logical.
% Call as `verify_reproduction; exit(double(~ans))` from a batch runner.

if nargin < 1 || isempty(manifestPath)
    d = dir(fullfile(mms.util.rootPath(), 'ifs-experiments', 'eval', 'results', ...
        'meta', 'run_gatec_manifest_*.json'));
    assert(~isempty(d), 'mms:no_manifest', 'no run_gatec_manifest_*.json found');
    [~, i] = max([d.datenum]);
    manifestPath = fullfile(d(i).folder, d(i).name);
end
if nargin < 2 || isempty(mode), mode = 'correctness'; end

% timing / run-varying artifacts: legitimately differ run-to-run
% (nary_rq2_timing*: the same-session unified wall-clock tables - registered
% under their own rq2_unified supplementary manifest, so a fresh unified
% session after a gate-c run must not fail the gate-c correctness check)
skipPat = {'rq3_cost', 'rq4_cost', 'rq4_surface', 'smt_baseline', ...
           'pbool_sweep', 'manifest', 'tightness_evidence', 'nary_rq2_timing'};
skipExt = {'.png', '.pdf', '.svg'};

txt = fileread(manifestPath);
ent = regexp(txt, '\{"file":\s*"([^"]+)",\s*"sha256":\s*"([0-9a-f]{64})"', 'tokens');
root = fullfile(mms.util.rootPath(), 'ifs-experiments', 'eval');

nOk = 0; nBad = 0; nSkip = 0; nMiss = 0; bad = {};
for i = 1:numel(ent)
    rel = ent{i}{1}; want = ent{i}{2};
    [~, base, ext] = fileparts(rel);
    if strcmp(mode, 'correctness') && ...
       (any(cellfun(@(p) contains(base, p), skipPat)) || any(strcmp(ext, skipExt)))
        nSkip = nSkip + 1; continue;
    end
    p = fullfile(root, strrep(rel, '/', filesep));
    if ~isfile(p), nMiss = nMiss + 1; bad{end+1} = ['MISSING ' rel]; continue; end %#ok<AGROW>
    got = evalutil.sha256(p);
    if strcmp(got, want), nOk = nOk + 1;
    else, nBad = nBad + 1; bad{end+1} = ['DIFFERS ' rel]; end %#ok<AGROW>
end

ok = (nBad == 0 && nMiss == 0);
fprintf('\n=== verify_reproduction (%s) ===\n', mode);
fprintf('manifest : %s\n', manifestPath);
fprintf('match %d | differ %d | missing %d | skipped(run-varying) %d\n', ...
    nOk, nBad, nMiss, nSkip);
for i = 1:numel(bad), fprintf('  %s\n', bad{i}); end
fprintf('RESULT: %s\n', tern(ok, 'PASS', 'FAIL'));
end

function s = tern(c, a, b), if c, s = a; else, s = b; end, end
