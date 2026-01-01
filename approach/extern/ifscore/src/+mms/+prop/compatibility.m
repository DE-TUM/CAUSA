function [Zs2, Zt2, Zjoint] = compatibility(Zs, Zt, Rel, mode)
% COMPATIBILITY - exact relational compatibility (spec Sec. 3): the central
% refinement operation of the relational formulation. Builds the two-model
% feasible region
%       F_e(Zs, Zt) = (Zs x Zt) cap R_e,   R_e = {(xs,xt) | Hs xs + Ht xt = h}
% as a constrained zonotope over the product space R^{ns+nt}, then returns
% its exact projections
%       Zs2 = pi_s(F_e) = Zs cap Gamma_{t->s}(Zt),
%       Zt2 = pi_t(F_e) = Zt cap Gamma_{s->t}(Zs).
%
% NO inverse or preimage of R_e is formed (that machinery leaves the
% propagation path, Gate 5). The relation is direction-agnostic: both
% projections come from the SAME joint; swapping which endpoint receives
% information needs no inverse relation.
%
% LATENT EXISTENTIAL COEFFICIENTS (spec Sec. 3, critical): projecting onto
% s yields generators [G_s; 0] whose zero columns are the target's
% coefficients xi_t. Those columns still occur in A_joint and are
% existential - they are NOT deleted. They are carried verbatim; only an
% exact elimination could remove them, and none is performed here (verified
% end-to-end: CORA's supportFunc and mms.decide.isEmpty preserve them).
%
% Continuous (CZ) endpoints. Boolean/mixed handling is a separate block.
%
% mode (4th arg, default 'product'):
%   'product' - the set-level Cartesian semantics of the relational theory:
%               the two coefficient spaces are INDEPENDENT; colliding ids
%               are relabelled fresh (see below). This is the semantics the
%               forest theorem (spec Sec. 7) is stated over.
%   'aligned' - the identity-aware conjunction semantics (design rule 3 /
%               F-1): shared generator ids denote the SAME uncertainty
%               factor and stay identified (fiber product). This is what
%               the legacy functional three-step did implicitly via
%               identity-aware intersect/preimage; the Gate-5 migrated
%               functional path uses it so shared-identity behavior (e.g.
%               the diamond conflict detection, App. G) is preserved
%               exactly. On factorized inputs the two modes coincide.

if nargin < 4, mode = 'product'; end
if ~any(strcmp(mode, {'product', 'aligned'}))
    error('mms:dimension_mismatch', 'mode must be ''product'' or ''aligned''.');
end
if ~isa(Zs, 'mms.rep.CZ') || ~isa(Zt, 'mms.rep.CZ')
    error('mms:dimension_mismatch', 'compatibility operates on two CZ.');
end
if ~isa(Rel, 'mms.prop.Relation')
    error('mms:dimension_mismatch', 'Rel must be a mms.prop.Relation.');
end
relDims = Rel.dims;   % hyperedge-aware: stacked-source dim vs target dim
if sum(relDims(1:end-1)) ~= Zs.n || relDims(end) ~= Zt.n
    error('mms:dimension_mismatch', ...
        'relation dims (ns=%d,nt=%d) must match Zs.n=%d, Zt.n=%d.', ...
        sum(relDims(1:end-1)), relDims(end), Zs.n, Zt.n);
end

ns = Zs.n; nt = Zt.n;

% Gamma requires the CARTESIAN product Zs x Zt: the two coefficient spaces
% must be treated as INDEPENDENT. `stack` is identity-aware and would merge
% any colliding generator ids into ONE shared coefficient - a correlated
% join, not the product. So enforce independence: relabel any id the two
% operands happen to share to a fresh id on the target side before
% stacking. (A genuinely shared factor is NOT expressed by an accidental
% id collision here; it is reified as a source node + relations, spec
% Sec. 8. This guarantees compatibility computes the product, never a
% hidden correlation.)
shared = intersect(Zs.ids, Zt.ids);
if strcmp(mode, 'aligned')
    shared = [];   % identified on purpose: identity-aware fiber product
end
if ~isempty(shared)
    tids = Zt.ids;
    fresh = mms.id.mint(numel(shared));
    for k = 1:numel(shared)
        tids(tids == shared(k)) = fresh(k);
    end
    Zt = mms.rep.CZ(Zt.c, Zt.G, Zt.A, Zt.b, tids);
end

% (Zs x Zt) as a joint CZ over R^{ns+nt}; ids now disjoint -> block-diagonal
% Cartesian product.
Zj = stack(Zs, Zt);
if isEmptyRep(Zj)
    Zs2 = mms.rep.CZ.emptySet(ns);
    Zt2 = mms.rep.CZ.emptySet(nt);
    Zjoint = mms.rep.CZ.emptySet(ns + nt);
    return;
end

rowsS = 1:ns;
rowsT = ns + (1:nt);
% hyperedge view (N_ARY_DESIGN.md): a k-ary relation is consumed as the
% binary relation on the stacked source product space - Hs = [H_1..H_{k-1}],
% Ht = H_k. k = 2 is the identity view; the selective coupling discipline
% (rows touch only declared coordinates) is unchanged.
[RHs, RHt, Rh] = stackedBinary(Rel);
[Ac, bc] = mms.internal.relationCoupling(Zj.c, Zj.G, rowsS, rowsT, ...
    RHs, RHt, Rh);
[Aall, ball] = mms.internal.dedupConstraints([Zj.A; Ac], [Zj.b; bc], Zj.ids);
Zjoint = mms.rep.CZ(Zj.c, Zj.G, Aall, ball, Zj.ids);

% exact projections; project keeps ALL generator columns and ALL
% constraints (existential xi survive)
Zs2 = project(Zjoint, rowsS);
Zt2 = project(Zjoint, rowsT);
end
