function [sys2, verdict] = sweep(sys, mode)
% SWEEP - the two-sweep schedule (Sec. 6.1): inward (leaves -> root), then
% outward (root -> leaves). One application of Def. 8 per edge per sweep;
% "the sweeps schedule such steps by position in the tree rather than by
% edge direction". Enforces (B1): a non-forest input raises
% mms:not_a_forest - NEVER a silent spanning tree (design rule 5, App. G).
%
%   [sys2, verdict] = mms.prop.sweep(sys)             two-sweep, full UPRs
%   [sys2, verdict] = mms.prop.sweep(sys, 'forward')  single ordered pass of
%                                                     steps 1-2 (Prop. 2
%                                                     ablation)
%
% verdict: .consistent (Corollary 1: F_T ≠ ∅ iff every Z_i ≠ ∅),
%          .emptyModels (indices), .sets (refined per-model sets, on
%          forests = pi_i(F_T), Thm. 2).

if nargin < 2, mode = 'full'; end
if ~any(strcmp(mode, {'full', 'forward'}))
    error('mms:dimension_mismatch', 'mode must be ''full'' or ''forward''.');
end

if ~mms.graph.isForest(sys)
    % Berge-acyclicity (B2, N_ARY_DESIGN.md): the bipartite incidence graph
    % (models + one aux node per hyperedge, membership edges - built by
    % mms.graph.expandedEdges) must be a forest. Per-node sweeps are NOT
    % decision-exact beyond this class (two-node-separator counterexample),
    % so a non-Berge input is refused - NEVER a silent surrogate.
    error('mms:not_berge_acyclic', ...
        ['the bipartite incidence graph of the UPR hypergraph is not a ' ...
         'forest (B2, Berge-acyclicity); refusing to propagate - per-node ' ...
         'sweeps are unsound beyond Berge-acyclic inputs (App. G). ' ...
         'Use mms.prop.conjoin for the shared-identity conjunction.']);
end

Z = {sys.models.init};

if strcmp(mode, 'forward')
    for k = 1:numel(sys.uprs)
        Z = applyEdge(sys, Z, k, 'forward');
    end
else
    inward = mms.graph.schedule(sys);
    for k = inward                          % leaves -> root
        Z = applyEdge(sys, Z, k, 'full');
    end
    for k = inward(end:-1:1)                % root -> leaves
        Z = applyEdge(sys, Z, k, 'full');
    end
end

models2 = sys.models;
for i = 1:numel(models2)
    models2(i).init = Z{i};
end
sys2 = mms.prop.System(models2, sys.uprs);
verdict = mms.internal.buildVerdict(Z);
end

% ------------------------------------------------------------------------

function Z = applyEdge(sys, Z, k, mode)
u = sys.uprs(k);
if isWide(u)
    src = Z(u.s);                            % cell of source sets
    [Zp, Zt2] = mms.prop.apply(u, src, Z{u.t}, mode);
    Z{u.t} = Zt2;
    if strcmp(mode, 'full')
        % write refined sources back: exact projections of the refined
        % product (block offsets in stacking order), for BOTH blocks - a
        % boolean hyperedge (Gate R3) refines the stacked boolean product,
        % so boolean source blocks project back exactly like continuous.
        off = 0; boff = 0;
        for j = 1:numel(u.s)
            Sj = Z{u.s(j)};
            pcj = blockDim(Sj); pbj = boolDim(Sj);
            if pcj > 0 && ~isempty(Zp.continuous)
                czj = project(Zp.continuous, off + (1:pcj));
            else
                czj = memberCont(Sj);
            end
            if pbj > 0 && ~isempty(Zp.boolean)
                lzj = project(Zp.boolean, boff + (1:pbj));
            else
                lzj = memberBool(Sj);
            end
            Z{u.s(j)} = mms.rep.MixedSet(czj, lzj);
            off = off + pcj; boff = boff + pbj;
        end
    end
else
    [Zs2, Zt2] = mms.prop.apply(u, Z{u.s}, Z{u.t}, mode);
    Z{u.t} = Zt2;
    if strcmp(mode, 'full')
        Z{u.s} = Zs2;
    end
end
end

function d = blockDim(S)
if isa(S, 'mms.rep.SetUnion'), S = S.members{1}; end
d = S.pc;
end

function d = boolDim(S)
if isa(S, 'mms.rep.SetUnion'), S = S.members{1}; end
d = S.pb;
end

function c = memberCont(S)
if isa(S, 'mms.rep.SetUnion'), S = S.members{1}; end
c = S.continuous;
end

function b = memberBool(S)
if isa(S, 'mms.rep.SetUnion'), S = S.members{1}; end
b = S.boolean;
end
