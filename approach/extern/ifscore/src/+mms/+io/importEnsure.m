function [sys, label] = importEnsure(path)
% IMPORTENSURE - lossless importer for the external generator's
% `ensure/instance` format, versions 1 AND 2 (API.md 5; field-by-field
% mapping in scenarios/schema/MAPPING.md). See the version policy below:
% v2 is additive (optional per-attribute `uncertainty_metadata`), which is
% rejected when non-null rather than silently dropped; v1 is not retired.
%
%  - canonical-rational strings parsed exactly; ANY JSON number in a
%    numeric slot is rejected (mms:invalid_schema), mirroring the format's
%    own fail-loud rule;
%  - structural ill-formedness (undeclared factor column, undeclared
%    attribute, unknown relation) => mms:invalid_schema;
%  - rationals cleared to exact integers: attributes by a global lcm L
%    (x' = L*x, a per-instance invertible diagonal transformation -
%    feasibility-invariant, label-preserving), correspondence rows by
%    per-row multipliers; any product beyond 2^53 => mms:import_overflow,
%    loud, never silently inexact;
%  - the injection delta is applied at import time exactly as the
%    generator's oracle does (le: r - delta, eq: r + delta, target row
%    only);
%  - the semantic `malformed` label (well-formed, base system without the
%    injection target infeasible) is detected by re-deciding the base
%    system and raises mms:malformed_instance - a diagnostic, never a
%    silent verdict (approved two-error-class ruling);
%  - factor columns become generator identities (sharing preserved);
%    correspondences become wide UPRs into auxiliary singleton/interval
%    targets (Remark 1 reification + App. F.6 wide-edge rule); `le` rows
%    use an EXACT slack interval [r - smax, r], smax from the interval-
%    arithmetic minimum of the row over the source sets - exact (not just
%    outward) for a single linear functional over independent factors.

BIG = 2^53;

if ~isfile(path)
    error('mms:invalid_schema', 'no such file: %s', path);
end
try
    doc = jsondecode(fileread(path));
catch err
    error('mms:invalid_schema', 'not valid JSON (%s): %s', path, err.message);
end
if ~isfield(doc, 'schema') || ~strcmp(doc.schema, 'ensure/instance')
    error('mms:invalid_schema', 'unexpected schema identifier');
end
% VERSION POLICY (Section 11-bis Gate 11b.5) - explicit, no silent dual
% behaviour. Both v1 and v2 are accepted. The v1 -> v2 delta is purely
% ADDITIVE: the only new field is an optional per-attribute
% `uncertainty_metadata`, which is null in every generated instance. That
% field is NOT modelled by this importer, so a non-null value is REJECTED
% below rather than silently dropped (dropping it could drop semantics).
% v1 is deliberately NOT retired: cached v1 corpora and the archived runs
% must remain importable.
if ~isfield(doc, 'version')
    error('mms:invalid_schema', 'missing ensure/instance version');
end
docVersion = string(doc.version);
if ~ismember(docVersion, ["1", "2"])
    error('mms:invalid_schema', ...
        'unsupported ensure/instance version "%s" (supported: 1, 2)', docVersion);
end
for f = {'factorspace', 'models', 'correspondences', 'injection', 'ground_truth'}
    if ~isfield(doc, f{1})
        error('mms:invalid_schema', '$.%s is required', f{1});
    end
end
k = doc.factorspace.n_factors;
label = char(doc.ground_truth.label);

% ---- parse models: exact rational centers/generators -------------------
mlist = asList(doc.models);
nM = numel(mlist);
attrIndex = containers.Map('KeyType', 'char', 'ValueType', 'any');
mdl = struct('id', {}, 'cN', {}, 'cD', {}, 'gN', {}, 'gD', {});
for m = 1:nM
    M = mlist{m};
    attrs = asList(M.attributes);
    nA = numel(attrs);
    cN = zeros(nA, 1); cD = ones(nA, 1);
    gN = zeros(nA, k); gD = ones(nA, k);
    for a = 1:nA
        A = attrs{a};
        % v2 additive field: not modelled here, so a non-null value fails
        % loudly instead of being silently dropped (version policy above).
        if isfield(A, 'uncertainty_metadata') && ~isempty(A.uncertainty_metadata)
            error('mms:invalid_schema', ...
                ['$.models[%d].attributes[%d].uncertainty_metadata is ' ...
                 'non-null; this importer does not model it and will not ' ...
                 'silently drop it'], m, a);
        end
        [cN(a), cD(a)] = parseRat(A.center, sprintf( ...
            '$.models[%d].attributes[%d].center', m, a));
        gen = A.generators;
        if ~isempty(gen)
            pairs = genPairs(gen);
            for p = 1:numel(pairs)
                col = pairs{p}{1};
                if ~(isnumeric(col) && isscalar(col) && mod(col,1) == 0 ...
                        && col >= 0 && col < k)
                    error('mms:invalid_schema', ...
                        'generator column %g outside factor space (k = %d)', ...
                        col, k);
                end
                [gN(a, col+1), gD(a, col+1)] = parseRat(pairs{p}{2}, ...
                    'generator coefficient');
            end
        end
        attrIndex([char(M.id) '.' char(A.id)]) = [m, a];
    end
    mdl(m) = struct('id', char(M.id), 'cN', cN, 'cD', cD, 'gN', gN, 'gD', gD);
end

% ---- global attribute scaling L = lcm of all attr denominators ---------
L = 1;
for m = 1:nM
    for d = [mdl(m).cD(:)', reshape(mdl(m).gD, 1, [])]
        L = lcmGuard(L, d, BIG);
    end
end
for m = 1:nM
    mdl(m).c = mulGuard(mdl(m).cN, L ./ mdl(m).cD, BIG);       % integers
    mdl(m).g = mulGuard(mdl(m).gN, L ./ mdl(m).gD, BIG);
end

% ---- correspondences: exact integer rows over scaled attributes --------
inj = doc.injection;
injTarget = '';
if isfield(inj, 'target') && ~isempty(inj.target), injTarget = char(inj.target); end
[dN, dD] = deal(0, 1);
if isfield(inj, 'delta') && ~isempty(inj.delta)
    [dN, dD] = parseRat(inj.delta, '$.injection.delta');
end

clist = asList(doc.correspondences);
corr = struct('id', {}, 'relation', {}, 'srcModels', {}, ...
    'coeffRow', {}, 'rhs', {}, 'isTarget', {});
for cix = 1:numel(clist)
    C = clist{cix};
    rel = char(C.relation);
    if ~any(strcmp(rel, {'eq', 'le'}))
        error('mms:invalid_schema', 'correspondence %s: unknown relation %s', ...
            char(C.id), rel);
    end
    terms = asList(C.terms);
    tm = zeros(1, numel(terms)); ta = zeros(1, numel(terms));
    aN = zeros(1, numel(terms)); aD = ones(1, numel(terms));
    for t = 1:numel(terms)
        ref = char(terms{t}.attr);
        if ~isKey(attrIndex, ref)
            error('mms:invalid_schema', ...
                'correspondence %s references undeclared attribute %s', ...
                char(C.id), ref);
        end
        loc = attrIndex(ref); tm(t) = loc(1); ta(t) = loc(2);
        [aN(t), aD(t)] = parseRat(terms{t}.coeff, 'coefficient');
    end
    [bN, bD] = parseRat(C.rhs, 'rhs');
    isTarget = strcmp(char(C.id), injTarget);
    % scaled rhs L*b, plus the generator-oracle's delta convention on the
    % target row: le -> r - delta, eq -> r + delta
    rN = bN * L; rD = bD;                      % L*b
    if isTarget && dN ~= 0
        if strcmp(rel, 'le'), sgn = -1; else, sgn = +1; end
        [rN, rD] = addFrac(rN, rD, sgn * dN * L, dD, BIG);
    end
    % per-row multiplier clears coefficient and rhs denominators
    Mr = 1;
    for d = [aD, rD], Mr = lcmGuard(Mr, d, BIG); end
    aInt = mulGuard(aN, Mr ./ aD, BIG);
    rInt = mulGuard(rN, Mr / rD, BIG);
    srcModels = unique(tm);
    row = struct('terms_m', tm, 'terms_a', ta, 'a', aInt);
    corr(cix) = struct('id', char(C.id), 'relation', rel, ...
        'srcModels', srcModels, 'coeffRow', row, ...
        'rhs', rInt, 'isTarget', isTarget);
end

% ---- malformed check (approved ruling): base system without the target -
if ~isempty(injTarget)
    keep = ~[corr.isTarget];
    if isBaseInfeasible(mdl, corr(keep), k)
        error('mms:malformed_instance', ...
            ['base system (injection target excluded) is infeasible: the ' ...
             'generator labels this instance malformed; refusing to decide it.']);
    end
end

% ---- build the System: factor ids, model blocks, aux targets -----------
fid = mms.id.mint(k);                          % one identity per factor
models = struct('name', {}, 'init', {});
for m = 1:nM
    used = find(any(mdl(m).g ~= 0, 1));
    cz = mms.rep.CZ(mdl(m).c, mdl(m).g(:, used), ...
        zeros(0, numel(used)), zeros(0, 1), fid(used));
    models(m) = struct('name', mdl(m).id, 'init', mms.rep.MixedSet(cz));
end
uprs = mms.prop.UPR.empty(1, 0);
for cix = 1:numel(corr)
    row = corr(cix).coeffRow;
    srcModels = corr(cix).srcModels;
    % coefficient row over the stacked source-attribute vectors
    widths = arrayfun(@(mm) numel(mdl(mm).c), srcModels);
    offs = [0 cumsum(widths(1:end-1))];
    F = zeros(1, sum(widths));
    for t = 1:numel(row.terms_m)
        blk = find(srcModels == row.terms_m(t), 1);
        F(offs(blk) + row.terms_a(t)) = F(offs(blk) + row.terms_a(t)) ...
            + row.a(t);
    end
    r = corr(cix).rhs;
    if strcmp(corr(cix).relation, 'eq')
        aux = mms.rep.MixedSet(mms.rep.CZ(r, zeros(1, 0)));
    else
        % exact slack interval [r - smax, r]: lo = exact minimum of the
        % row over the source sets (interval arithmetic is EXACT for one
        % linear functional over independent factors)
        lo = 0; span = 0;
        for t0 = 1:numel(srcModels)
            mm = srcModels(t0);
            seg = F(offs(t0) + (1:widths(t0)));
            lo = lo + seg * mdl(mm).c;
        end
        colSum = zeros(1, k);
        for t0 = 1:numel(srcModels)
            mm = srcModels(t0);
            seg = F(offs(t0) + (1:widths(t0)));
            colSum = colSum + seg * mdl(mm).g;
        end
        span = sum(abs(colSum));
        lo = lo - span;
        smax = max(0, r - lo);
        aux = mms.rep.MixedSet(mms.rep.fromInterval(r - smax, r));
    end
    models(end+1) = struct('name', ['corr:' corr(cix).id], ...
        'init', aux); %#ok<AGROW>
    % Gate R4 lowering: the corr-node transfer x_aux = F x_src becomes the
    % relational form directly (narrow: fromAffine; wide: fromWideAffine
    % over the per-source column blocks).
    ntAux = size(F, 1);
    if numel(srcModels) > 1
        srcDims = arrayfun(@(ix) models(ix).init.pc, srcModels);
        corrRel = mms.prop.Relation.fromWideAffine(F, zeros(ntAux, 1), srcDims);
    else
        corrRel = mms.prop.Relation.fromAffine(F, zeros(ntAux, 1));
    end
    uprs(end+1) = mms.prop.UPR(srcModels, numel(models), corrRel); %#ok<AGROW>
end
sys = mms.prop.System(models, uprs, label);
end

% ========================================================================

function tf = isBaseInfeasible(mdl, corrKeep, k)
% feasibility of the base rows over eps in [-1,1]^k, decided by OUR LP
% (mirrors the generator oracle's build_epsilon_system with the target
% excluded): reduced rows (sum a*g)*eps rel (rhs - sum a*c); le rows via
% exact slack coefficients s = smax/2 + (smax/2)*xi_s, xi_s in [-1,1].
nLe = nnz(strcmp({corrKeep.relation}, 'le'));
gamma = k + nLe;
A = zeros(0, gamma); b = zeros(0, 1);
slack = 0;
for cix = 1:numel(corrKeep)
    row = corrKeep(cix).coeffRow;
    hRow = zeros(1, k); cc = 0;
    for t = 1:numel(row.terms_m)
        mm = row.terms_m(t); aa = row.terms_a(t);
        hRow = hRow + row.a(t) * mdl(mm).g(aa, :);
        cc = cc + row.a(t) * mdl(mm).c(aa);
    end
    rr = corrKeep(cix).rhs - cc;
    newRow = zeros(1, gamma);
    newRow(1:k) = hRow;
    if strcmp(corrKeep(cix).relation, 'eq')
        A(end+1, :) = newRow; b(end+1, 1) = rr; %#ok<AGROW>
    else
        lo = -sum(abs(hRow));                  % exact min of h*eps
        smax = max(0, rr - lo);
        slack = slack + 1;
        newRow(k + slack) = smax / 2;
        A(end+1, :) = newRow; b(end+1, 1) = rr - smax / 2; %#ok<AGROW>
    end
end
Z = mms.rep.CZ(zeros(k, 1), [eye(k), zeros(k, nLe)], A, b, ...
    mms.id.mint(gamma));
tf = mms.decide.isEmpty(Z);
end

function pairs = genPairs(gen)
% generators arrive as [[col, "coeff"], ...]; jsondecode may give a cell
% of cells, a cell of 1x2 cells, or (single pair) a 1x2 cell
if isempty(gen), pairs = {}; return; end
if iscell(gen) && numel(gen) == 2 && ~iscell(gen{1})
    pairs = {gen};                      % single [col, coeff]
elseif iscell(gen)
    pairs = reshape(gen, 1, []);
else
    error('mms:invalid_schema', 'generators must be [col, coeff] pairs');
end
end

function [n, d] = parseRat(s, where)
if isnumeric(s)
    error('mms:invalid_schema', ...
        '%s: JSON number in a numeric slot (canonical rationals are strings)', ...
        where);
end
s = char(s);
parts = strsplit(s, '/');
n = str2double(parts{1});
if numel(parts) == 1
    d = 1;
elseif numel(parts) == 2
    d = str2double(parts{2});
else
    error('mms:invalid_schema', '%s: bad rational "%s"', where, s);
end
if isnan(n) || isnan(d) || d <= 0 || mod(n,1) ~= 0 || mod(d,1) ~= 0
    error('mms:invalid_schema', '%s: bad rational "%s"', where, s);
end
end

function L = lcmGuard(L, d, BIG)
L = L / gcd(L, d) * d;
if L > BIG
    error('mms:import_overflow', ...
        'lcm scaling exceeded 2^53; refusing to be silently inexact');
end
end

function v = mulGuard(a, f, BIG)
v = a .* f;
if any(abs(v(:)) > BIG)
    error('mms:import_overflow', ...
        'scaled value exceeded 2^53; refusing to be silently inexact');
end
end

function [n, d] = addFrac(n1, d1, n2, d2, BIG)
d = d1 / gcd(d1, d2) * d2;
n = n1 * (d / d1) + n2 * (d / d2);
g = gcd(abs(n) + (n == 0), d);
n = n / g; d = d / g;
if abs(n) > BIG || d > BIG
    error('mms:import_overflow', 'rational arithmetic exceeded 2^53');
end
end

function L = asList(v)
if iscell(v), L = v(:)';
elseif isstruct(v), L = num2cell(v(:)');
else, L = num2cell(v(:)');
end
end
