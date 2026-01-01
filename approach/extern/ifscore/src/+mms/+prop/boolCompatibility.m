function [Ls2, Lt2, Ljoint] = boolCompatibility(Ls, Lt, Rel, mode)
% BOOLCOMPATIBILITY - exact relational compatibility over GF(2)
% (Gate 9.3), the discrete mirror of mms.prop.compatibility:
%
%   F_e(Ls, Lt) = (Ls x Lt) cap R_e,  R_e = {(xs,xt) | Hs xs (+) Ht xt = h}
%
% built as a constrained logical zonotope over B^(ns+nt) and projected
% exactly onto both endpoints. Intersections of GF(2)-affine cosets are
% affine subspaces, so everything here is EXACT; emptiness is decided
% eagerly by the representation's own elimination
% (mms.internal.gf2Feasible). No preimage is formed. Latent (zero-column)
% coefficients survive projection and stay constrained through the joint
% constraint block (LZ.project keeps all columns).
%
% mode (default 'product'):
%   'product' - Cartesian semantics: coefficient spaces independent;
%               colliding ids relabelled fresh on the target side.
%   'aligned' - identity-aware fiber product (design rule 3 / F-1):
%               shared ids stay identified.
% The modes coincide on factorized ids (pinned by BoolCompatibilityTest).
%
% Joint construction goes through mms.internal.fieldRelationCoupling
% against the relation's Field handle (non-negotiable 7).

if nargin < 4, mode = 'product'; end
if ~any(strcmp(mode, {'product', 'aligned'}))
    error('mms:dimension_mismatch', 'mode must be ''product'' or ''aligned''.');
end
if ~isa(Ls, 'mms.rep.LZ') || ~isa(Lt, 'mms.rep.LZ')
    error('mms:dimension_mismatch', 'boolCompatibility operates on two LZ.');
end
if ~isa(Rel, 'mms.prop.BoolRelation')
    error('mms:dimension_mismatch', 'Rel must be a mms.prop.BoolRelation.');
end
relDims = Rel.dims;   % hyperedge-aware: stacked-source dim vs target dim
if sum(relDims(1:end-1)) ~= Ls.n || relDims(end) ~= Lt.n
    error('mms:dimension_mismatch', ...
        'relation dims (ns=%d,nt=%d) must match Ls.n=%d, Lt.n=%d.', ...
        sum(relDims(1:end-1)), relDims(end), Ls.n, Lt.n);
end

ns = Ls.n; nt = Lt.n;

% Cartesian product requires independent coefficient spaces; aligned mode
% identifies shared ids on purpose (see compatibility.m for the rationale)
if strcmp(mode, 'product')
    shared = intersect(Ls.ids, Lt.ids);
    if ~isempty(shared)
        tids = Lt.ids;
        fresh = mms.id.mint(numel(shared));
        for k = 1:numel(shared)
            tids(tids == shared(k)) = fresh(k);
        end
        Lt = mms.rep.LZ(Lt.c, Lt.G, tids, Lt.Ab, Lt.bb);
    end
end

Lj = stack(Ls, Lt);
if isEmptyRep(Lj)
    Ls2 = mms.rep.LZ.emptySet(ns);
    Lt2 = mms.rep.LZ.emptySet(nt);
    Ljoint = mms.rep.LZ.emptySet(ns + nt);
    return;
end

rowsS = 1:ns;
rowsT = ns + (1:nt);
Fd = Rel.field;
[RHs, RHt, Rh] = stackedBinary(Rel);   % k-ary = binary on the stacked sources
[Ac, bc] = mms.internal.fieldRelationCoupling(Fd, Lj.c, Lj.G, ...
    rowsS, rowsT, RHs, RHt, Rh);
Aall = [Lj.Ab; Ac];
ball = [Lj.bb; bc];
if ~mms.internal.gf2Feasible(Aall, ball)
    Ls2 = mms.rep.LZ.emptySet(ns);
    Lt2 = mms.rep.LZ.emptySet(nt);
    Ljoint = mms.rep.LZ.emptySet(ns + nt);
    return;
end
Ljoint = mms.rep.LZ(Lj.c, Lj.G, Lj.ids, Aall, ball);

Ls2 = project(Ljoint, rowsS);
Lt2 = project(Ljoint, rowsT);
end
