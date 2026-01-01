function nMismatch = ra_run_fixtures(outDir)
%RA_RUN_FIXTURES  Run the audit on every fixture and compare with the expectation.
%   Writes <outDir>/fixtures_run.csv (the run) and <outDir>/fixtures_compare.txt
%   (one line per compared item). An expectation is never adjusted: a
%   mismatch is reported as a finding.

    here = fileparts(mfilename('fullpath'));
    root = causa_root();
    if nargin < 1, outDir = fullfile(root, 'results', 'rq1_audit', 'rerun', 'audit_corpus'); end
    if exist(outDir, 'dir') ~= 7, mkdir(outDir); end
    files = dir(fullfile(root, 'subjects', 'fixtures', 'audit', '*.json'));

    results = struct('run', {}, 'scenario', {}, 'R', {});
    lines = {};
    nMismatch = 0;
    for k = 1:numel(files)
        path = fullfile(files(k).folder, files(k).name);
        raw = jsondecode(fileread(path));
        A = ra_load_arch(raw);
        R = ra_audit(A);
        results(end+1) = struct('run', 'fixtures', 'scenario', raw.id, 'R', R); %#ok<AGROW>
        [m, L] = compare(raw, R);
        nMismatch = nMismatch + m;
        lines = [lines, L]; %#ok<AGROW>
        fprintf('%-45s %s\n', raw.id, ternary(m == 0, 'MATCH', sprintf('%d MISMATCH', m)));
    end
    ra_write_csv(results, fullfile(outDir, 'fixtures_run.csv'));
    f = fopen(fullfile(outDir, 'fixtures_compare.txt'), 'w');
    fprintf(f, '%s\n', lines{:});
    fprintf(f, 'fixtures: %d, mismatching items: %d\n', numel(files), nMismatch);
    fclose(f);
    fprintf('fixtures: %d, mismatching items: %d\n', numel(files), nMismatch);
end


function [m, L] = compare(raw, R)
    m = 0; L = {};
    id = raw.id;
    exp = raw.expected;
    got = R.rules;
    ids = {got.rule_id};
    % map expected rule ids (jsondecode keeps q1.. as field names)
    fn = fieldnames(exp.rules);
    for k = 1:numel(fn)
        e = exp.rules.(fn{k});
        i = find(strcmp(ids, fn{k}));
        if isempty(i), [m, L] = bad(m, L, id, fn{k}, 'rule missing from output', ''); continue; end
        g = got(i);
        [m, L] = chk(m, L, id, [fn{k} '.status'], e.status, g.status);
        if isfield(e, 'conditional')
            [m, L] = chk(m, L, id, [fn{k} '.conditional'], sprintf('%d', e.conditional), ...
                         sprintf('%d', g.conditional));
        end
        if isfield(e, 'corpus_issue')
            [m, L] = chk(m, L, id, [fn{k} '.corpus_issue'], sprintf('%d', e.corpus_issue), ...
                         sprintf('%d', g.corpus_issue));
        end
        if strcmp(e.status, 'undefined')
            [m, L] = chk(m, L, id, [fn{k} '.reasons'], strjoin(sort(cs(e.reasons)), ';'), ...
                         strjoin(sort(strsplit(g.reasons, ';')), ';'));
        end
        if strcmp(e.status, 'defined')
            [m, L] = chk(m, L, id, [fn{k} '.group'], strjoin(sort(cs(e.group)), ','), g.group);
            [m, L] = chk(m, L, id, [fn{k} '.redundancy'], e.redundancy, g.redundancy);
        end
    end
    % groups
    eg = exp.groups;
    if isstruct(eg), eg = num2cell(eg(:)'); end
    gotKeys = arrayfun(@(G) strjoin(G.base_elements, ','), R.groups, 'UniformOutput', false);
    seen = false(1, numel(R.groups));
    for k = 1:numel(eg)
        E = eg{k};
        key = strjoin(sort(cs(E.base_elements)), ',');
        j = find(strcmp(gotKeys, key));
        if isempty(j), [m, L] = bad(m, L, id, ['group ' key], 'missing', ''); continue; end
        seen(j) = true;
        G = R.groups(j);
        [m, L] = chk(m, L, id, ['group ' key ' rules'], setkey(cs(E.rules)), setkey(G.rules));
        [m, L] = chk(m, L, id, ['group ' key ' contradiction'], contra_txt(E.contradiction), ...
                     G.contradiction);
        [m, L] = chk(m, L, id, ['group ' key ' mus'], setsetkey(E.mus), setsetkey(G.mus));
        [m, L] = chk(m, L, id, ['group ' key ' equivalence'], setsetkey(E.equivalence_classes), ...
                     setsetkey(G.equivalence_classes));
        if G.near
            L{end+1} = sprintf('%s | group %s | NOTE near-boundary decision present', id, key);
        end
    end
    for j = find(~seen)
        [m, L] = bad(m, L, id, ['group ' gotKeys{j}], 'unexpected group in output', '');
    end
end

function [m, L] = chk(m, L, id, what, e, g)
    if strcmp(e, g)
        L{end+1} = sprintf('%s | %s | ok | %s', id, what, e);
    else
        [m, L] = bad(m, L, id, what, e, g);
    end
end

function [m, L] = bad(m, L, id, what, e, g)
    m = m + 1;
    L{end+1} = sprintf('%s | %s | MISMATCH | expected %s | got %s', id, what, e, g);
end

function c = cs(x)
%CS  jsondecode list of strings -> row cellstr.
    if isempty(x), c = {};
    elseif ischar(x), c = {x};
    elseif iscell(x), c = cellfun(@char, x(:)', 'UniformOutput', false);
    else, c = cellstr(x)';
    end
end

function k = setkey(c), k = strjoin(sort(c), ' '); end

function k = setsetkey(x)
%SETSETKEY  canonical text of a set of sets of rule ids.
    if isempty(x), k = ''; return; end
    if iscell(x) && ~isempty(x) && all(cellfun(@ischar, x))
        x = {x};                       % jsondecode collapsed [[a,b]] into {a;b}
    end
    parts = cellfun(@(s) ['{' setkey(cs(s)) '}'], x(:)', 'UniformOutput', false);
    k = strjoin(sort(parts), ';');
end

function t = contra_txt(x)
%CONTRA_TXT  expected contradiction: true/false -> '1'/'0'; 'undecided' kept.
    if ischar(x) || isstring(x), t = char(x); else, t = sprintf('%d', x); end
end

function s = ternary(c, a, b)
    if c, s = a; else, s = b; end
end
