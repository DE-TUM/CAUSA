function [Zs2, Zt2, steps] = apply(upr, Zs, Zt, mode)
% APPLY - one application of Def. 8: transfer sigma(Zs) = F*Zs (+) {f},
% target refinement Zt' = sigma(Zs) ∩ Zt, source refinement
% Zs' = Zs ∩ sigma^{-1}(Zt'). Exact, no reduction (B3); identity layer
% preserved throughout (design rule 3).
%
%   mode 'full' (default) - all three steps
%   mode 'forward'        - steps 1-2 only, Zs2 = Zs (Prop. 2 ablation)
%
% Wide edges (App. F.6): Zs is a cell array of source sets; they are
% stacked identity-aware into the product source space and the refined
% product is returned as Zs2.
%
% Piecewise maps (App. F.2): branch-wise as finite unions; guard lifting
% uses the constrained preimage of the coordinate projection and follows
% its minting rule. Branches keep the original parameter IDs.
%
% steps: .transfer (sigma(Zs) blockwise; unmapped blocks carry the target
% block), .target (= Zt2), .source (= Zs2, [] in forward mode).

if nargin < 4, mode = 'full'; end
if ~any(strcmp(mode, {'full', 'forward'}))
    error('mms:dimension_mismatch', 'mode must be ''full'' or ''forward''.');
end
forward = strcmp(mode, 'forward');

% --- wide edge: stack sources into the product space --------------------
% Gate 10.4: once stacked, a wide (additive fan-in) edge is structurally an
% ordinary binary relational edge - stacked source, single target - so it
% takes the SAME relational route as every other edge. No wide/narrow
% distinction remains on the propagation path.
if iscell(Zs)
    Zs = stackMixed(Zs);
end

sig = upr.sigma;
if isa(sig, 'mms.prop.PiecewiseMap')
    % Gate 9.5/9.6: a piecewise edge is a finite union of relations, one
    % per branch - every branch step routes relationally (both blocks,
    % wide sources included: the stacked source is one binary endpoint);
    % the legacy per-branch three-step is retired. Guard lifting stays a
    % set construction (constrained preimage of a coordinate projection,
    % full-row-rank, mints 0).
    [Zs2, Zt2, steps] = applyPiecewise(sig, Zs, Zt, forward);
elseif isa(sig, 'mms.prop.Relation')
    [Zs2, Zt2, steps] = applyRelationalAny(sig, Zs, Zt, forward);
elseif isa(sig, 'mms.prop.BoolRelation')
    [Zs2, Zt2, steps] = applyBoolRelationalAny(sig, Zs, Zt, forward);
elseif isa(sig, 'mms.prop.DiscreteRelation')
    [Zs2, Zt2, steps] = applyDiscreteRelationalAny(sig, Zs, Zt, forward);
elseif isa(sig, 'mms.prop.BlockRelation')
    % block-diagonal relation pair on one hyperedge (Gate R4): each block
    % routes through its own relational path on the uncoupled blocks (B4).
    [Zs2, Zt2, steps] = applyBlockPairAny(sig.cont, sig.disc, Zs, Zt, forward);
else
    error('mms:dimension_mismatch', ...
        'unsupported sigma class %s (the functional AffineMap path is retired).', class(sig));
end
end

% ========================================================================

function [Zs2, Zt2, steps] = applyRelationalAny(rel, Zs, Zt, forward)
% relational edge (Gate 4): one set-level step
%   Zt' = Zt ∩ Γ_{s->t}(Zs),  Zs' = Zs ∩ Γ_{t->s}(Zt)   [full mode]
% both as exact projections of (Zs x Zt) ∩ R via mms.prop.compatibility -
% no image, no preimage. The set-level Cartesian product is the operation
% the forest theorem is stated over; compatibility enforces it (id
% collisions relabelled), so repeated application in the two sweeps is
% idempotent at set level. Distributes over unions like the affine path.
if isa(Zs, 'mms.rep.SetUnion') || isa(Zt, 'mms.rep.SetUnion')
    sMem = asMembers(Zs); tMem = asMembers(Zt);
    ms = {}; mt = {};
    for i = 1:numel(sMem)
        for j = 1:numel(tMem)
            [a, b] = applyRelational(rel, sMem{i}, tMem{j}, forward);
            ms{end+1} = a; mt{end+1} = b; %#ok<AGROW>
        end
    end
    Zs2 = mms.rep.SetUnion(ms); Zt2 = mms.rep.SetUnion(mt);
    steps = struct('transfer', [], 'target', {Zt2}, 'source', {Zs2});
    if forward, Zs2 = Zs; steps.source = []; end
else
    [Zs2, Zt2, steps] = applyRelational(rel, Zs, Zt, forward);
end
end

function [Zs2, Zt2, steps] = applyBoolRelationalAny(rel, Zs, Zt, forward)
% Boolean relational edge (Gate 9.4): the GF(2) mirror of
% applyRelationalAny - one set-level step via boolCompatibility; Boolean
% blocks required on both models, continuous blocks pass through
% untouched. Distributes over unions.
if isa(Zs, 'mms.rep.SetUnion') || isa(Zt, 'mms.rep.SetUnion')
    sMem = asMembers(Zs); tMem = asMembers(Zt);
    ms = {}; mt = {};
    for i = 1:numel(sMem)
        for j = 1:numel(tMem)
            [a, b] = applyBoolRelational(rel, sMem{i}, tMem{j}, forward);
            ms{end+1} = a; mt{end+1} = b; %#ok<AGROW>
        end
    end
    Zs2 = mms.rep.SetUnion(ms); Zt2 = mms.rep.SetUnion(mt);
    steps = struct('transfer', [], 'target', {Zt2}, 'source', {Zs2});
    if forward, Zs2 = Zs; steps.source = []; end
else
    [Zs2, Zt2, steps] = applyBoolRelational(rel, Zs, Zt, forward);
end
end

function [Zs2, Zt2, steps] = applyDiscreteRelationalAny(rel, Zs, Zt, forward)
% general finite-field discrete relational edge (Gate 10.3): the DZ mirror
% of applyBoolRelationalAny - one set-level step via discreteCompatibility
% on the discrete block; continuous/Boolean blocks pass through untouched.
if isa(Zs, 'mms.rep.SetUnion') || isa(Zt, 'mms.rep.SetUnion')
    sMem = asMembers(Zs); tMem = asMembers(Zt);
    ms = {}; mt = {};
    for i = 1:numel(sMem)
        for j = 1:numel(tMem)
            [a, b] = applyDiscreteRelational(rel, sMem{i}, tMem{j}, forward);
            ms{end+1} = a; mt{end+1} = b; %#ok<AGROW>
        end
    end
    Zs2 = mms.rep.SetUnion(ms); Zt2 = mms.rep.SetUnion(mt);
    steps = struct('transfer', [], 'target', {Zt2}, 'source', {Zs2});
    if forward, Zs2 = Zs; steps.source = []; end
else
    [Zs2, Zt2, steps] = applyDiscreteRelational(rel, Zs, Zt, forward);
end
end

function [Zs2, Zt2, steps] = applyDiscreteRelational(rel, Zs, Zt, forward)
dzS = Zs.discrete; dzT = Zt.discrete;
if isempty(dzS) || isempty(dzT)
    error('mms:dimension_mismatch', ...
        'a DiscreteRelation edge needs discrete blocks on both models.');
end
[sD, tD, joint] = mms.prop.discreteCompatibility(dzS, dzT, rel, modeOf(rel));
Zt2 = mms.rep.MixedSet(Zt.continuous, Zt.boolean, tD);
if forward
    Zs2 = Zs;
    srcOut = [];
else
    Zs2 = mms.rep.MixedSet(Zs.continuous, Zs.boolean, sD);
    srcOut = Zs2;
end
steps = struct('transfer', [], 'target', {Zt2}, 'source', {srcOut}, ...
    'joint', {joint});
end

function [Zs2, Zt2, steps] = applyBoolRelational(rel, Zs, Zt, forward)
lzS = Zs.boolean; czS = Zs.continuous;
lzT = Zt.boolean; czT = Zt.continuous;
if isempty(lzS) || isempty(lzT)
    error('mms:dimension_mismatch', ...
        'a BoolRelation edge needs Boolean blocks on both models.');
end
[sB, tB, joint] = mms.prop.boolCompatibility(lzS, lzT, rel, modeOf(rel));
Zt2 = mms.rep.MixedSet(czT, tB, Zt.discrete);
if forward
    Zs2 = Zs;
    srcOut = [];
else
    Zs2 = mms.rep.MixedSet(czS, sB, Zs.discrete);
    srcOut = Zs2;
end
steps = struct('transfer', [], 'target', {Zt2}, 'source', {srcOut}, ...
    'joint', {joint});
end

function [Zs2, Zt2, steps] = applyRelational(rel, Zs, Zt, forward)
% continuous-only relation on one MixedSet pair; Boolean blocks pass
% through untouched (refinement-neutral for a continuous relation).
czS = Zs.continuous; lzS = Zs.boolean;
czT = Zt.continuous; lzT = Zt.boolean;
if isempty(czS) || isempty(czT)
    error('mms:dimension_mismatch', ...
        'a Relation edge needs continuous blocks on both models.');
end
[sC, tC, joint] = mms.prop.compatibility(czS, czT, rel, modeOf(rel));
Zt2 = mms.rep.MixedSet(tC, lzT, Zt.discrete);
if forward
    Zs2 = Zs;
    srcOut = [];
else
    Zs2 = mms.rep.MixedSet(sC, lzS);
    srcOut = Zs2;
end
% no transfer step exists relationally (no image is formed); the joint is
% exposed instead for step observability
steps = struct('transfer', [], 'target', {Zt2}, 'source', {srcOut}, ...
    'joint', {joint});
end

% ========================================================================

function [Zs2, Zt2, steps] = applyBlockPairAny(cr, dr, Zs, Zt, forward)
% distribute over unions; plain MixedSet stays MixedSet. Both blocks route
% relationally (the retired AffineMap's block-diagonal action, Gate R4).
if isa(Zs, 'mms.rep.SetUnion') || isa(Zt, 'mms.rep.SetUnion')
    sMem = asMembers(Zs); tMem = asMembers(Zt);
    ms = {}; mt = {};
    for i = 1:numel(sMem)
        for j = 1:numel(tMem)
            [a, b] = applyBlockPair(cr, dr, sMem{i}, tMem{j}, forward);
            ms{end+1} = a; mt{end+1} = b; %#ok<AGROW>
        end
    end
    Zs2 = mms.rep.SetUnion(ms); Zt2 = mms.rep.SetUnion(mt);
    steps = struct('transfer', [], 'target', {Zt2}, 'source', {Zs2});
    if forward, Zs2 = Zs; steps.source = []; end
else
    [Zs2, Zt2, steps] = applyBlockPair(cr, dr, Zs, Zt, forward);
end
end

function [Zs2, Zt2, steps] = applyBlockPair(cr, dr, Zs, Zt, forward)
% one hyperedge application of a block-diagonal relation pair: the
% continuous relation refines the continuous blocks, the GF(2)/field
% relation the Boolean blocks; blocks are uncoupled (B4). No image is
% formed (relational contract: steps.transfer = []).
czS = Zs.continuous; lzS = Zs.boolean;
czT = Zt.continuous; lzT = Zt.boolean;
hasC = ~isempty(cr);
hasB = ~isempty(dr);
if hasC && (isempty(czS) || isempty(czT))
    error('mms:dimension_mismatch', ...
        'continuous relation needs continuous blocks on both models.');
end
if hasB && (isempty(lzS) || isempty(lzT))
    error('mms:dimension_mismatch', ...
        'Boolean relation needs Boolean blocks on both models.');
end
if hasC
    [sC, tC] = mms.prop.compatibility(czS, czT, cr, 'aligned');
else
    sC = czS; tC = czT;
end
if hasB
    [sB, tB] = mms.prop.boolCompatibility(lzS, lzT, dr, 'aligned');
else
    sB = lzS; tB = lzT;
end
Zt2 = mms.rep.MixedSet(tC, tB, Zt.discrete);  % discrete block passes through
if forward
    Zs2 = Zs;
    srcOut = [];
else
    Zs2 = mms.rep.MixedSet(sC, sB, Zs.discrete);
    srcOut = Zs2;
end
steps = struct('transfer', [], 'target', {Zt2}, 'source', {srcOut});
end

% ========================================================================

function [Zs2, Zt2, steps] = applyPiecewise(sig, Zs, Zt, forward)
sMem = asMembers(Zs); tMem = asMembers(Zt);
brs = sig.branches;
ms = {}; mt = {};
for i = 1:numel(sMem)
    for b = 1:numel(brs)
        mms.instr.bump('branch');   % category 6: piecewise branch enumeration
        restricted = restrictToGuard(sMem{i}, brs(b));
        % branch transfers lower per-branch to relations (Gate R4): the
        % branch F/f data becomes Relation.fromAffine, an optional Fb/fb
        % block BoolRelation.fromLogical - same block-diagonal routing.
        brC = []; brB = [];
        if ~isempty(brs(b).F)
            brC = mms.prop.Relation.fromAffine(brs(b).F, brs(b).f);
        end
        if isfield(brs(b), 'Fb') && ~isempty(brs(b).Fb)
            brB = mms.prop.BoolRelation.fromLogical(brs(b).Fb, brs(b).fb);
        end
        if isempty(brC) && isempty(brB)
            error('mms:dimension_mismatch', 'branch %d has no map.', b);
        end
        for j = 1:numel(tMem)
            [a, t2] = applyBlockPair(brC, brB, restricted, tMem{j}, forward);
            if forward, a = restricted; end
            ms{end+1} = a; mt{end+1} = t2; %#ok<AGROW>
        end
    end
end
Zs2 = mms.rep.SetUnion(ms);
Zt2 = mms.rep.SetUnion(mt);
steps = struct('transfer', [], 'target', {Zt2}, 'source', {Zs2});
if forward
    Zs2 = Zs;
    steps.source = [];
end
end

function R = restrictToGuard(S, branch)
% guard lifting (design rule 6): restrict the source to
% {x | x_coords in guard}, via the constrained preimage of the coordinate
% projection - inherits its minting rule; original parameter IDs survive.
cz = S.continuous;
k = numel(branch.coords);
P = zeros(k, cz.n);
for j = 1:k
    P(j, branch.coords(j)) = 1;
end
czR = preimage(cz, P, zeros(k, 1), branch.guard.continuous);
R = mms.rep.MixedSet(czR, S.boolean);
end

% ========================================================================

function mem = asMembers(S)
if isa(S, 'mms.rep.SetUnion')
    mem = S.members;
else
    mem = {S};
end
end

function S = stackMixed(cellSets)
% identity-aware product of source sets (wide edge, App. F.6)
czs = {}; lzs = {};
for i = 1:numel(cellSets)
    Si = cellSets{i};
    if ~isa(Si, 'mms.rep.MixedSet')
        error('mms:dimension_mismatch', ...
            'wide-edge sources must be MixedSet objects.');
    end
    if ~isempty(Si.continuous), czs{end+1} = Si.continuous; end %#ok<AGROW>
    if ~isempty(Si.boolean),    lzs{end+1} = Si.boolean;    end %#ok<AGROW>
end
if isempty(czs), czP = []; elseif isscalar(czs), czP = czs{1};
else, czP = stack(czs{:}); end
if isempty(lzs), lzP = []; elseif isscalar(lzs), lzP = lzs{1};
else, lzP = stack(lzs{:}); end
S = mms.rep.MixedSet(czP, lzP);
end

function m = modeOf(rel)
% application semantics per relation provenance (Gate R4): relations
% LOWERED from the retired functional path carry aligned=true and apply
% identity-aware ('aligned', design rule 3), exactly as AffineMap did; raw
% relations keep the set-level 'product' semantics of the relational
% theory (Gate 4). On id-disjoint endpoints the two modes coincide.
if rel.aligned, m = 'aligned'; else, m = 'product'; end
end
