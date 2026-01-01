function [Ds2, Dt2, Djoint] = discreteCompatibility(Ds, Dt, Rel, mode)
% DISCRETECOMPATIBILITY - exact relational compatibility over a finite
% field (Gate 10.3), the field-generic generalization of
% mms.prop.boolCompatibility (the GF(2)/LZ case):
%
%   F_e(Ds, Dt) = (Ds x Dt) cap R_e,  R_e = {Hs xs + Ht xt = h}  over F
%
% built as a constrained DZ over F^(ns+nt) and projected exactly onto both
% endpoints. Intersections of affine subspaces over a field are affine
% subspaces -> EXACT; emptiness via mms.internal.fieldFeasible; no
% preimage; latent (zero-column) coefficients survive projection.
% Coupling through mms.internal.fieldRelationCoupling against Rel.field.
% Modes 'product' (default, id-collision relabel) / 'aligned'
% (identity-aware), coinciding on factorized ids.

if nargin < 4, mode = 'product'; end
if ~any(strcmp(mode, {'product', 'aligned'}))
    error('mms:dimension_mismatch', 'mode must be ''product'' or ''aligned''.');
end
if ~isa(Ds, 'mms.rep.DZ') || ~isa(Dt, 'mms.rep.DZ')
    error('mms:dimension_mismatch', 'discreteCompatibility operates on two DZ.');
end
if ~isa(Rel, 'mms.prop.DiscreteRelation')
    error('mms:dimension_mismatch', 'Rel must be a mms.prop.DiscreteRelation.');
end
F = Rel.field;
if Ds.field.order() ~= F.order() || Dt.field.order() ~= F.order()
    error('mms:field_mismatch', 'relation and operands must share the field.');
end
relDims = Rel.dims;   % hyperedge-aware: stacked-source dim vs target dim
if sum(relDims(1:end-1)) ~= Ds.n || relDims(end) ~= Dt.n
    error('mms:dimension_mismatch', ...
        'relation dims (ns=%d,nt=%d) must match Ds.n=%d, Dt.n=%d.', ...
        sum(relDims(1:end-1)), relDims(end), Ds.n, Dt.n);
end

ns = Ds.n; nt = Dt.n;

if strcmp(mode, 'product')
    shared = intersect(Ds.ids, Dt.ids);
    if ~isempty(shared)
        tids = Dt.ids;
        fresh = mms.id.mint(numel(shared));
        for k = 1:numel(shared)
            tids(tids == shared(k)) = fresh(k);
        end
        Dt = mms.rep.DZ(Dt.c, Dt.G, tids, F, Dt.A, Dt.b);
    end
end

Dj = stack(Ds, Dt);
if isEmptyRep(Dj)
    Ds2 = mms.rep.DZ.emptySet(ns, F);
    Dt2 = mms.rep.DZ.emptySet(nt, F);
    Djoint = mms.rep.DZ.emptySet(ns + nt, F);
    return;
end

rowsS = 1:ns;
rowsT = ns + (1:nt);
[RHs, RHt, Rh] = stackedBinary(Rel);   % k-ary = binary on the stacked sources
[Ac, bc] = mms.internal.fieldRelationCoupling(F, Dj.c, Dj.G, ...
    rowsS, rowsT, RHs, RHt, Rh);
Aall = [Dj.A; double(Ac)];
ball = [Dj.b; double(bc)];
if ~mms.internal.fieldFeasible(F, Aall, ball)
    Ds2 = mms.rep.DZ.emptySet(ns, F);
    Dt2 = mms.rep.DZ.emptySet(nt, F);
    Djoint = mms.rep.DZ.emptySet(ns + nt, F);
    return;
end
Djoint = mms.rep.DZ(Dj.c, Dj.G, Dj.ids, F, Aall, ball);

Ds2 = project(Djoint, rowsS);
Dt2 = project(Djoint, rowsT);
end
