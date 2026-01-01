function check_anonymization()
% CHECK_ANONYMIZATION - grep all git-TRACKED files against the denylist
% (design rule 8: no names, usernames, affiliations, or hostnames in tracked
% files). Patterns come from tools/denylist.txt (tracked, placeholders and
% generic shapes only) plus tools/denylist.local.txt (gitignored, concrete
% values). Errors with identifier mms:anonymization on any hit.
%
% Placeholder lines of the form <NAME> are checked as the literal text
% "<NAME>" so an accidentally committed unfilled placeholder is also caught.

toolsDir = fileparts(mfilename('fullpath'));
repoRoot = fileparts(toolsDir);

patterns = readPatterns(fullfile(toolsDir, 'denylist.txt'));
localFile = fullfile(toolsDir, 'denylist.local.txt');
if isfile(localFile)
    patterns = [patterns, readPatterns(localFile)];
else
    % warn, don't fail (approved 2026-08-06): CI machines have only the
    % generic tracked patterns; a RELEASE TAG may only be cut after this
    % check passes on a machine where the local list is present.
    warning('mms:anonymization', ...
        ['tools/denylist.local.txt absent: only generic patterns checked. ' ...
         'Do not cut a release tag from this machine.']);
end
if isempty(patterns)
    error('mms:anonymization', 'Denylist is empty; refusing to pass vacuously.');
end

[st, fileList] = system(sprintf('git -C "%s" ls-files', repoRoot));
if st ~= 0
    error('mms:anonymization', 'git ls-files failed: %s', fileList);
end
files = splitlines(strtrim(fileList));

hits = {};
for i = 1:numel(files)
    fp = fullfile(repoRoot, files{i});
    if ~isfile(fp), continue; end
    txt = fileread(fp);
    % the denylist itself defines the patterns; skip self-matches
    if endsWith(files{i}, 'tools/denylist.txt'), continue; end
    for p = 1:numel(patterns)
        if ~isempty(regexpi(txt, patterns{p}, 'once'))
            hits{end+1} = sprintf('%s : /%s/', files{i}, patterns{p}); %#ok<AGROW>
        end
    end
end

if ~isempty(hits)
    error('mms:anonymization', 'Anonymization violations:\n  %s', ...
        strjoin(hits, sprintf('\n  ')));
end
fprintf('check_anonymization: %d tracked files clean against %d patterns.\n', ...
    numel(files), numel(patterns));
end

function pats = readPatterns(file)
lines = splitlines(fileread(file));
pats = {};
for i = 1:numel(lines)
    ln = strtrim(lines{i});
    if isempty(ln) || startsWith(ln, '#'), continue; end
    if startsWith(ln, '<') && endsWith(ln, '>')
        ln = regexptranslate('escape', ln);   % literal placeholder
    end
    pats{end+1} = ln; %#ok<AGROW>
end
end
