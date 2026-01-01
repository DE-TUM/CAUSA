function writeScenario(sys, path)
% WRITESCENARIO - serialize a System to schema v1 JSON (API.md 5). Custom
% stable writer, NOT jsonencode: doubles at 17 significant digits (%.17g,
% bit-exact on re-read), fixed key order and formatting (byte-identical
% re-serialization), generator identities normalized to a canonical
% 1..K numbering by first appearance (sharing explicit, file-stable).

if ~isa(sys, 'mms.prop.System')
    error('mms:dimension_mismatch', 'writeScenario expects a System.');
end

% canonical id normalization
idMap = containers.Map('KeyType', 'int64', 'ValueType', 'double');
    function out = canonIds(ids)
        out = zeros(1, numel(ids));
        for ii = 1:numel(ids)
            key = int64(ids(ii));
            if ~isKey(idMap, key)
                idMap(key) = idMap.Count + 1;
            end
            out(ii) = idMap(key);
        end
    end

parts = {};
parts{end+1} = '{"schema_version": 1';
parts{end+1} = sprintf(', "name": %s', jstr('scenario'));
if ~isempty(sys.label)
    parts{end+1} = sprintf(', "label": %s', jstr(sys.label));
end

% ---- models ------------------------------------------------------------
mparts = {};
for i = 1:numel(sys.models)
    S = sys.models(i).init;
    mp = sprintf('{"id": %s', jstr(sys.models(i).name));
    if isa(S, 'mms.rep.SetUnion')
        ups = cellfun(@(m) memberJson(m, @canonIds), S.members, ...
            'UniformOutput', false);
        mp = [mp, ', "union": [', strjoin(ups, ', '), ']']; %#ok<AGROW>
    else
        mp = [mp, memberFields(S, @canonIds)]; %#ok<AGROW>
    end
    mparts{end+1} = [mp '}']; %#ok<AGROW>
end
parts{end+1} = [', "models": [', strjoin(mparts, ', '), ']'];

% ---- relations ---------------------------------------------------------
rparts = {};
names = {sys.models.name};
for k = 1:numel(sys.uprs)
    u = sys.uprs(k);
    srcNames = cellfun(@(ix) jstr(names{ix}), num2cell(u.s), ...
        'UniformOutput', false);
    rp = sprintf('{"source": [%s], "target": %s, "map": %s}', ...
        strjoin(srcNames, ', '), jstr(names{u.t}), ...
        mapJson(u.sigma, @canonIds));
    rparts{end+1} = rp; %#ok<AGROW>
end
parts{end+1} = [', "relations": [', strjoin(rparts, ', '), ']}'];

txt = [parts{:}];
fid = fopen(path, 'w');
cleaner = onCleanup(@() fclose(fid));
fwrite(fid, txt);
end

% ========================================================================

function s = memberFields(S, canonIds)
s = '';
if ~isempty(S.continuous)
    s = [s, ', "continuous": ', czJson(S.continuous, canonIds)];
end
if ~isempty(S.boolean)
    s = [s, ', "boolean": ', lzJson(S.boolean, canonIds)];
end
end

function s = memberJson(S, canonIds)
s = ['{', regexprep(memberFields(S, canonIds), '^, ', ''), '}'];
end

function s = czJson(Z, canonIds)
s = sprintf('{"c": %s, "G": %s, "A": %s, "b": %s, "ids": %s}', ...
    jvec(Z.c), jmat(Z.G), jmat(Z.A), jvec(Z.b), jints(canonIds(Z.ids)));
end

function s = lzJson(L, canonIds)
s = sprintf('{"c": %s, "G": %s, "ids": %s}', ...
    jints(double(L.c')), jmat01(L.G), jints(canonIds(L.ids)));
end

function s = mapJson(sig, canonIds)
if isa(sig, 'mms.prop.PiecewiseMap')
    bps = {};
    for b = sig.branches
        bp = sprintf(['{"coords": %s, "guard": %s, "F": %s, "f": %s'], ...
            jints(b.coords), memberJson(b.guard, canonIds), ...
            jmat(b.F), jvec(b.f));
        bps{end+1} = [bp '}']; %#ok<AGROW>
    end
    s = sprintf('{"type": "piecewise", "branches": [%s]}', ...
        strjoin(bps, ', '));
else
    % Gate R4: relational sigmas serialize back to type:"affine" (schema v1
    % is unchanged; scenario files are never rewritten). The functional form
    % is recovered from the target-identity block of stackedBinary: F = -Hs,
    % f = h (over GF(2): Fb = Hs since -F = F). A relation whose target
    % block is not the identity has no schema-v1 encoding -> invalid_schema.
    [F, f, Fb, fb] = functionalForm(sig);
    s = '{"type": "affine"';
    if ~isempty(F)
        s = [s, sprintf(', "F": %s, "f": %s', jmat(F), jvec(f))];
    end
    if ~isempty(Fb)
        s = [s, sprintf(', "Fb": %s, "fb": %s', ...
            jmat01(Fb), jints(double(fb')))];
    end
    s = [s '}'];
end
end

function [F, f, Fb, fb] = functionalForm(sig)
F = []; f = []; Fb = logical([]); fb = logical([]);
if isa(sig, 'mms.prop.BlockRelation')
    if ~isempty(sig.cont), [F, f] = contFunctional(sig.cont); end
    if ~isempty(sig.disc), [Fb, fb] = discFunctional(sig.disc); end
elseif isa(sig, 'mms.prop.Relation')
    [F, f] = contFunctional(sig);
elseif isa(sig, 'mms.prop.DiscreteRelation')
    [Fb, fb] = discFunctional(sig);
else
    error('mms:invalid_schema', ...
        'sigma class %s has no schema-v1 encoding.', class(sig));
end
end

function [F, f] = contFunctional(rel)
[Hs, Ht, h] = stackedBinary(rel);
if ~isequal(Ht, eye(size(Ht, 1)))
    error('mms:invalid_schema', ...
        ['only functional-form relations (target block = identity) have a ' ...
         'schema-v1 "affine" encoding.']);
end
F = -Hs; f = h;
end

function [Fb, fb] = discFunctional(rel)
[Hs, Ht, h] = stackedBinary(rel);
if ~isequal(logical(Ht), logical(eye(size(Ht, 1))))
    error('mms:invalid_schema', ...
        ['only functional-form GF(2) relations (target block = identity) ' ...
         'have a schema-v1 "affine" encoding.']);
end
Fb = logical(Hs); fb = logical(h);   % over GF(2), -F = F
end

% ---- primitive encoders (fixed formats) --------------------------------

function s = jstr(x)
s = ['"', strrep(char(x), '"', '\"'), '"'];
end

function s = jnum(x)
if x == floor(x) && abs(x) < 2^53
    s = sprintf('%d', x);
else
    s = sprintf('%.17g', x);
end
end

function s = jvec(v)
s = ['[', strjoin(arrayfun(@jnum, v(:)', 'UniformOutput', false), ', '), ']'];
end

function s = jints(v)
s = ['[', strjoin(arrayfun(@(x) sprintf('%d', x), v(:)', ...
    'UniformOutput', false), ', '), ']'];
end

function s = jmat(M)
rows = cell(1, size(M, 1));
for r = 1:size(M, 1)
    rows{r} = jvec(M(r, :));
end
s = ['[', strjoin(rows, ', '), ']'];
end

function s = jmat01(M)
rows = cell(1, size(M, 1));
for r = 1:size(M, 1)
    rows{r} = jints(double(M(r, :)));
end
s = ['[', strjoin(rows, ', '), ']'];
end
