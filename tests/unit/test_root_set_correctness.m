function [npass, nfail] = test_root_set_correctness()
%TEST_ROOT_SET_CORRECTNESS  Every returned root must actually BE a root.
%
%   STEP-2 ROLE: FAILING TEST. Expected to FAIL on HEAD.
%
%   WHAT MAKES THIS DIFFERENT FROM THE PATH COUNT. Defect B (under-count,
%   query_backward.m:15 and :32-37 — the single global visited_edges set) is
%   usually stated as lost paths: 21 of 202 on the rebuilt corpus, 1 of 51 on
%   the committed one. That is a wrong NUMBER. This file asserts the stronger
%   and simpler property underneath it, which is violated as a wrong ANSWER:
%
%       every element of `sources` has no incoming edge.
%
%   query_backward.m:39-42 declares the current node a root whenever it finds
%   no UNVISITED parent edge. When a shared edge has already been consumed by
%   an earlier path, a node with perfectly good incoming edges satisfies that
%   condition, and the truncated prefix is reported as a root. The caller has
%   no way to tell such a phantom from a real exogenous source: it is not
%   flagged, and the returned path simply begins at an interior node. Anything
%   consuming `sources` — attribution, RQ4 repairability, the source ranking
%   in the paper — is then reading sources that do not exist in the model.
%
%   GROUND TRUTH is definitional, not measured: a root is a node with zero
%   in-edges, and query_backward.m:9-11 documents exactly that contract
%   ("root node IDs (nodes with no incoming edges)"). The expected phantom
%   count is therefore ZERO on every part of both corpora, and no expected
%   value is taken from what the implementation produces. The per-part
%   phantom inventory the sweep prints is a FINDING, not a fixture: it is
%   reported for the record and never asserted against a stored number.
%
%   SWEEP. All 28 certified parts of mmscore.io.corpus(), on BOTH corpora:
%     rebuilt   — the working tree (425 relations / 432 elements)
%     committed — resolved out of git at COMMITTED_SHA below, so it is
%                 bit-identical to the corpus that carries RQ2 and RQ4 and
%                 cannot drift against a vendored copy
%
%   SUBSTRATE-FREE BY DESIGN, as in tests/test_path_completeness_railway.m:
%   query_backward reads only .source_id / .target_id / .blocked, so the
%   graph is built straight from each scenario's consistency_relations. No
%   iFS core, no CORA, no LP.

    fprintf('\n=== root-set correctness: phantom roots across both corpora ===\n');
    npass = 0; nfail = 0;

    % Corpus of record for RQ2/RQ4, immediately before the rebuild landed.
    COMMITTED_SHA = '0d76e6c';

    corpora = { ...
        'rebuilt',   '', ...
        ; 'committed', COMMITTED_SHA};

    for ci = 1:size(corpora, 1)
        label = corpora{ci, 1};
        sha   = corpora{ci, 2};
        if ~isempty(sha)
            % SKIP (documented, causa-rp-0.19): the anonymized package has no source git history to resolve 0d76e6c
            fprintf('  [SKIP] %s corpus at %s: the anonymized package has no source git history\n', label, sha);
            continue
        end
        [p, f] = sweep_corpus(label, sha);
        npass = npass + p; nfail = nfail + f;
    end

    fprintf('--- test_root_set_correctness: %d passed, %d failed ---\n', ...
            npass, nfail);
end


function [npass, nfail] = sweep_corpus(label, sha)
%SWEEP_CORPUS  Check every certified part of one corpus for phantom roots.
    npass = 0; nfail = 0;
    fprintf('\n  [%s corpus]\n', label);

    doms = mmscore.io.corpus(); dataDir = fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset');

    n_parts = 0; n_phantom = 0; n_parts_hit = 0; n_missing = 0;
    report = {};

    for di = 1:numel(doms)
        dom = doms(di);
        json_path = fullfile(dataDir, dom.json_file);

        if ~isempty(sha)
            json_path = materialize(json_path, sha);
            if isempty(json_path)
                [npass, nfail] = tally(false, npass, nfail, ...
                    sprintf('%s: cannot resolve %s at %s', ...
                            label, dom.json_file, sha));
                continue;
            end
        end

        edges = relation_edges(json_path);
        graph = build_graph(edges);

        for pi = 1:numel(dom.certified_parts)
            part = dom.certified_parts{pi};
            n_parts = n_parts + 1;

            if ~any(strcmp(edges(:), part))
                n_missing = n_missing + 1;
                report{end+1} = sprintf('    %-14s %-12s  SYMBOL ABSENT', ...
                                        dom.name, part); %#ok<AGROW>
                continue;
            end

            sources = query_backward(graph, part);
            roots   = unique(sources);

            % A phantom is a returned root that HAS an incoming edge.
            phantom = {};
            for ri = 1:numel(roots)
                if any(strcmp(edges(:, 2), roots{ri}))
                    phantom{end+1} = roots{ri}; %#ok<AGROW>
                end
            end

            if ~isempty(phantom)
                n_parts_hit = n_parts_hit + 1;
                n_phantom   = n_phantom + numel(phantom);
                report{end+1} = sprintf('    %-14s %-12s  %d phantom: %s', ...
                    dom.name, part, numel(phantom), ...
                    strjoin(phantom(:)', ', ')); %#ok<AGROW>
            end
        end
    end

    fprintf('    swept %d certified parts (%d symbol(s) absent from this corpus)\n', ...
            n_parts, n_missing);
    if isempty(report)
        fprintf('    no phantom roots\n');
    else
        for i = 1:numel(report), fprintf('%s\n', report{i}); end
    end

    [npass, nfail] = tally(n_missing == 0, npass, nfail, ...
        sprintf('%s: every certified part resolves in the corpus (%d absent)', ...
                label, n_missing));

    [npass, nfail] = tally(n_phantom == 0, npass, nfail, ...
        sprintf(['%s: every returned root has zero in-edges ' ...
                 '(%d phantom root(s) across %d of %d parts)'], ...
                label, n_phantom, n_parts_hit, n_parts));
end


% ---------------------------------------------------------------------------
% corpus resolution
% ---------------------------------------------------------------------------

function out = materialize(json_path, sha)
%MATERIALIZE  Extract JSON_PATH as it stood at SHA into a temp file.
%   Resolved from git rather than from a vendored copy so the committed
%   corpus is bit-identical to the one carrying the numbers of record and
%   cannot silently drift. Mirrors the `system('git -C ...')` pattern already
%   used by mmscore.coreRoot to pin the iFS core.
    out = '';
    repo = mmscore.repoRoot();
    rel  = strrep(json_path, [repo filesep], '');
    rel  = strrep(rel, filesep, '/');
    rel  = collapse_updirs(rel);

    dest = fullfile(tempdir, sprintf('mmscore_%s_%s', sha, strrep(rel, '/', '_')));
    if isfile(dest)
        out = dest;
        return;
    end

    cmd = sprintf('git -C "%s" show %s:%s', repo, sha, rel);
    [st, txt] = system(cmd);
    if st ~= 0
        return;
    end
    fid = fopen(dest, 'w');
    if fid < 0, return; end
    fwrite(fid, txt);
    fclose(fid);
    out = dest;
end


function p = collapse_updirs(p)
%COLLAPSE_UPDIRS  Resolve 'a/b/../c' to 'a/c' — git show needs a clean path.
%   The deltaiot entry in mmscore.io.corpus reaches out of the dataset dir
%   with '..', which is legal on disk but not as a git tree path.
    parts = strsplit(p, '/');
    out = {};
    for i = 1:numel(parts)
        if strcmp(parts{i}, '..')
            if ~isempty(out), out(end) = []; end
        elseif ~strcmp(parts{i}, '.') && ~isempty(parts{i})
            out{end+1} = parts{i}; %#ok<AGROW>
        end
    end
    p = strjoin(out, '/');
end


function edges = relation_edges(json_path)
%RELATION_EDGES  {source_symbol, target_symbol} for every consistency relation.
    raw = jsondecode(fileread(json_path));
    if iscell(raw), sc = raw{1}; else, sc = raw(1); end

    ids = {}; syms = {};
    models = as_cell(sc.models);
    for m = 1:numel(models)
        els = as_cell(models{m}.elements);
        for e = 1:numel(els)
            ids{end+1}  = els{e}.id;     %#ok<AGROW>
            syms{end+1} = els{e}.symbol; %#ok<AGROW>
        end
    end

    rels = as_cell(sc.consistency_relations);
    edges = cell(numel(rels), 2);
    for r = 1:numel(rels)
        edges{r, 1} = syms{strcmp(ids, rels{r}.from_element_id)};
        edges{r, 2} = syms{strcmp(ids, rels{r}.to_element_id)};
    end
end


function c = as_cell(x)
%AS_CELL  jsondecode yields a struct array when entries share a schema and a
%   cell array when they do not. Normalise to cell so callers index uniformly.
    if iscell(x)
        c = x;
    else
        c = arrayfun(@(k) x(k), 1:numel(x), 'UniformOutput', false);
    end
end


function graph = build_graph(edges)
    graph = trace_graph_init();
    z_ref = struct('c', 0, 'G', 1);
    for k = 1:size(edges, 1)
        ev = trace_event(edges{k, 1}, edges{k, 2}, 'parametric', 1, 0, z_ref, k);
        graph = trace_graph_add_event(graph, ev);
    end
end


function [np, nf] = tally(ok, np, nf, name)
    if ok, np = np + 1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf + 1; fprintf('   [FAIL] %s\n', name);
    end
end
