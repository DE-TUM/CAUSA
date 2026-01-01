function [sys2, verdict] = conjoin(sys)
% CONJOIN - shared-identity conjunction (App. G "recovery via shared
% generator identity", App. F.3): all edge coupling rows are applied once,
% in any order, on ONE joint coefficient system built by identity-aware
% stacking; per-model sets are the exact projections. Exact on any graph
% (the diamond probe) at the cost of component-global constraint systems;
% deliberately OUTSIDE the Thm. 2 forest guarantee and does NOT enforce
% (B1). Idempotent and order-independent (App. G).

n = numel(sys.models);
czs = cell(1, n);
for i = 1:n
    S = sys.models(i).init;
    if ~isa(S, 'mms.rep.MixedSet') || ~isempty(S.boolean)
        error('mms:internal', ...
            'conjoin currently supports purely continuous MixedSet models.');
    end
    czs{i} = S.continuous;
end

% joint identity-aware product; row ranges per model
J = stack(czs{:});
rowsOf = cell(1, n);
off = 0;
for i = 1:n
    rowsOf{i} = off + (1:czs{i}.n);
    off = off + czs{i}.n;
end

% one coupling block per UPR, in any order (affine only)
Aadd = zeros(0, J.nGen); badd = zeros(0, 1);
for k = 1:numel(sys.uprs)
    u = sys.uprs(k);
    if isa(u.sigma, 'mms.prop.Relation')
        Rel = u.sigma;                     % hyperedge (n-ary) or binary relation
    elseif isa(u.sigma, 'mms.prop.BlockRelation') && ~isempty(u.sigma.cont)
        Rel = u.sigma.cont;                % continuous block of a mixed edge
    else
        error('mms:internal', 'conjoin supports relational continuous edges only.');
    end
    srcRows = [rowsOf{u.s}];
    % SHARED relational construction (Gate 2): route the functional edge
    % through the same coupling primitive compatibility uses, so conjoin
    % and the pairwise operator cannot drift apart. x_t = F x_s + f is the
    % relation Hs=-F, Ht=I, h=f (mms.prop.Relation.fromAffine). The rows
    % differ from the former inline form by an overall sign only (same set;
    % dedup sign-canonicalizes) - verified by DiamondTest staying green.
    [RHs, RHt, Rh] = stackedBinary(Rel);   % k-ary = binary on the stacked sources
    [Ae, be] = mms.internal.relationCoupling(J.c, J.G, srcRows, ...
        rowsOf{u.t}, RHs, RHt, Rh);
    Aadd = [Aadd; Ae]; badd = [badd; be]; %#ok<AGROW>
end
Jc = mms.rep.CZ(J.c, J.G, [J.A; Aadd], [J.b; badd], J.ids);

Z = cell(1, n);
for i = 1:n
    Z{i} = mms.rep.MixedSet(project(Jc, rowsOf{i}));
end

models2 = sys.models;
for i = 1:n
    models2(i).init = Z{i};
end
sys2 = mms.prop.System(models2, sys.uprs);
verdict = mms.internal.buildVerdict(Z);
end
