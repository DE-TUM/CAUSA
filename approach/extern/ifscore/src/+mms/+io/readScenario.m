function sys = readScenario(path)
% READSCENARIO - parse + validate a schema v1 scenario (API.md 5).
% Violations raise mms:invalid_schema with a path-precise message. File
% ids are canonical (1..K); they are remapped onto freshly minted session
% ids preserving EQUALITY (sharing is identity, never position).

if ~isfile(path)
    error('mms:invalid_schema', 'no such file: %s', path);
end
try
    doc = jsondecode(fileread(path));
catch err
    error('mms:invalid_schema', 'not valid JSON (%s): %s', path, err.message);
end
need(doc, 'schema_version', '$');
if ~isequal(doc.schema_version, 1)
    error('mms:invalid_schema', '$.schema_version must be 1');
end
need(doc, 'models', '$'); need(doc, 'relations', '$');

% file-id -> fresh session id, minted on first appearance
fileIds = containers.Map('KeyType', 'double', 'ValueType', 'int64');
    function ids = sessionIds(fileIdVec)
        ids = zeros(1, numel(fileIdVec), 'int64');
        for ii = 1:numel(fileIdVec)
            k = fileIdVec(ii);
            if ~isKey(fileIds, k)
                fileIds(k) = mms.id.mint(1);
            end
            ids(ii) = fileIds(k);
        end
    end

models = asList(doc.models);
names = cell(1, numel(models));
inits = cell(1, numel(models));
for i = 1:numel(models)
    m = models{i};
    need(m, 'id', sprintf('$.models[%d]', i));
    names{i} = char(m.id);
    if isfield(m, 'union') && ~isempty(m.union)
        members = asList(m.union);
        ms = cellfun(@(u) parseMember(u, sprintf('$.models[%d].union', i), ...
            @sessionIds), members, 'UniformOutput', false);
        inits{i} = mms.rep.SetUnion(ms);
    else
        inits{i} = parseMember(m, sprintf('$.models[%d]', i), @sessionIds);
    end
end
modelStruct = struct('name', names, 'init', inits);

rels = asList(doc.relations);
uprs = mms.prop.UPR.empty(1, 0);
for k = 1:numel(rels)
    r = rels{k};
    where = sprintf('$.relations[%d]', k);
    need(r, 'source', where); need(r, 'target', where); need(r, 'map', where);
    src = cellfun(@(s) findModel(char(s), names, where), ...
        asList(r.source), 'UniformOutput', true);
    tgt = findModel(char(r.target), names, where);
    sig = parseMap(r.map, [where '.map'], @sessionIds);
    if isstruct(sig)
        % type:"affine" lowers AT LOAD to relations (Gate R4, schema
        % unchanged): F narrow -> fromAffine, F wide -> fromWideAffine
        % (source dims from the parsed models), Fb -> BoolRelation,
        % F+Fb -> BlockRelation. Scenario files are never rewritten.
        sig = lowerAffine(sig, inits, src(:)', [where '.map']);
    end
    uprs(end+1) = mms.prop.UPR(src(:)', tgt, sig); %#ok<AGROW>
end

label = '';
if isfield(doc, 'label'), label = char(doc.label); end
sys = mms.prop.System(modelStruct, uprs, label);
end

% ========================================================================

function S = parseMember(m, where, sessionIds)
cz = []; lz = [];
if isfield(m, 'continuous') && ~isempty(m.continuous)
    c = m.continuous;
    need(c, 'c', [where '.continuous']); need(c, 'G', [where '.continuous']);
    need(c, 'ids', [where '.continuous']);
    n = numel(c.c);
    G = asMatrix(c.G, n, numel(c.ids));
    if isfield(c, 'A') && ~isempty(c.b)
        A = asMatrix(c.A, numel(c.b), numel(c.ids));
        b = c.b(:);
    else
        A = zeros(0, numel(c.ids)); b = zeros(0, 1);
    end
    cz = mms.rep.CZ(c.c(:), G, A, b, sessionIds(c.ids(:)'));
end
if isfield(m, 'boolean') && ~isempty(m.boolean)
    bb = m.boolean;
    need(bb, 'c', [where '.boolean']); need(bb, 'G', [where '.boolean']);
    need(bb, 'ids', [where '.boolean']);
    n = numel(bb.c);
    G = logical(asMatrix(bb.G, n, numel(bb.ids)));
    lz = mms.rep.LZ(logical(bb.c(:)), G, sessionIds(bb.ids(:)'));
end
if isempty(cz) && isempty(lz)
    error('mms:invalid_schema', '%s has neither block', where);
end
S = mms.rep.MixedSet(cz, lz);
end

function sig = parseMap(m, where, sessionIds)
need(m, 'type', where);
switch char(m.type)
    case 'affine'
        F = []; f = []; Fb = logical([]); fb = logical([]);
        if isfield(m, 'F'), F = asMatrixFree(m.F); f = m.f(:); end
        if isfield(m, 'Fb')
            Fb = logical(asMatrixFree(m.Fb)); fb = logical(m.fb(:));
        end
        % raw descriptor; lowered to relations at the UPR-assembly site,
        % where the source models (and their dims) are in scope.
        sig = struct('F', {F}, 'f', {f}, 'Fb', {Fb}, 'fb', {fb});
    case 'piecewise'
        brRaw = asList(m.branches);
        for i = 1:numel(brRaw)
            b = brRaw{i};
            need(b, 'coords', sprintf('%s.branches[%d]', where, i));
            need(b, 'guard', sprintf('%s.branches[%d]', where, i));
            br(i) = struct( ...
                'coords', b.coords(:)', ...
                'guard', parseMember(b.guard, ...
                    sprintf('%s.branches[%d].guard', where, i), sessionIds), ...
                'F', asMatrixFree(b.F), 'f', b.f(:)); %#ok<AGROW>
        end
        sig = mms.prop.PiecewiseMap(br);
    otherwise
        error('mms:invalid_schema', '%s.type unknown: %s', where, char(m.type));
end
end

function ix = findModel(name, names, where)
ix = find(strcmp(name, names), 1);
if isempty(ix)
    error('mms:invalid_schema', '%s references unknown model "%s"', where, name);
end
end

function need(s, f, where)
if ~isfield(s, f)
    error('mms:invalid_schema', '%s.%s is required', where, f);
end
end

function L = asList(v)
if iscell(v), L = v(:)';
elseif isstruct(v), L = num2cell(v(:)');
else, L = num2cell(v(:)');
end
end

function M = asMatrix(raw, rows, cols)
M = asMatrixFree(raw);
if isempty(M), M = zeros(rows, cols); end
if ~isequal(size(M), [rows cols])
    % jsondecode collapses single-row/col shapes; recover when count fits
    if numel(M) == rows * cols
        M = reshape(M(:), cols, rows)';
    else
        error('mms:invalid_schema', 'matrix must be %d x %d', rows, cols);
    end
end
end

function M = asMatrixFree(raw)
if iscell(raw)
    M = cell2mat(cellfun(@(r) r(:)', raw(:), 'UniformOutput', false));
else
    M = raw;
    if isvector(M), M = M(:)'; end
end
end

function sig = lowerAffine(raw, inits, srcIdx, where)
% Gate R4: lower a type:"affine" descriptor to the relational core.
hasF = ~isempty(raw.F); hasB = ~isempty(raw.Fb);
wide = numel(srcIdx) > 1;
cr = []; dr = [];
if hasF
    if wide
        srcDims = zeros(1, numel(srcIdx));
        for i = 1:numel(srcIdx)
            srcDims(i) = inits{srcIdx(i)}.pc;
        end
        cr = mms.prop.Relation.fromWideAffine(raw.F, raw.f, srcDims);
    else
        cr = mms.prop.Relation.fromAffine(raw.F, raw.f);
    end
end
if hasB
    if wide
        error('mms:invalid_schema', ...
            '%s: wide Boolean transfers are outside the lowered fragment.', where);
    end
    dr = mms.prop.BoolRelation.fromLogical(raw.Fb, raw.fb);
end
if hasF && hasB
    sig = mms.prop.BlockRelation(cr, dr);
elseif hasF
    sig = cr;
elseif hasB
    sig = dr;
else
    error('mms:invalid_schema', '%s: affine map with neither F nor Fb.', where);
end
end
