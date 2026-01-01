function r = certified_extent_lp(results, sym)
%CERTIFIED_EXTENT_LP  LP-exact marginal of the BOUNDED QUANTITY behind a
%   certified spec-bound symbol, half-width convention (consistent with
%   design_freedom_kept / the RQ1 freedom metric).
%
%   r = certified_extent_lp(results, sym)
%
%   Repair's certified target `sym` is a spec bound (T_motor_max, d_brake_max,
%   ...) reached by a constraint_based relation. The threshold symbol itself
%   has NO generators of its own — its true LP marginal is 0 (it is exactly
%   the consistency-pinned symbol the RQ1 fix excludes from the freedom
%   denominator). What repair actually constrains, and what can threaten
%   certification, is the BOUNDED QUANTITY flowing toward the bound (T_motor,
%   d_safe, ...): the constraint_based edge's source_id, a genuine free
%   dimension with generators. This function returns that quantity's LP-exact
%   marginal, so repair's certified extent is measured LP-exact on the same
%   kind of dimension RQ1 measures.
%
%   Harvest matches edge_radius (latest non-blocked incoming edge -> z_ref);
%   the bounded-quantity ROW within that z_ref is:
%     - projected constraint_based view (rows < n_global): local row 1
%       (project_relation_view orders rows [source, target], so the threshold
%       is row 2 and the bounded quantity is row 1);
%     - global set (rows == n_global): the source_id's global index;
%     - 1-row view: row 1.
%   This row rule is validated against the per-domain audit table (all 11
%   corpus domains match). Marginal is lp_marginal_radius(G,A,b,q)/2 when the
%   set carries a nonzero constraint, else the exact closed form sum|G(q,:)|.
%
%   Returns 0 when the bounded quantity is itself consistency-pinned (extent
%   0) or blocked or absent — the caller classifies that as STRUCTURAL
%   (certification holds with no repair), never as eps = 0.5*0.

    r = 0;
    best_step = -1;
    was_blocked = false;
    Z = [];
    src_id = '';
    for k = 1:numel(results.graph.edges)
        e = results.graph.edges{k};
        if strcmp(e.target_id, sym)
            if e.blocked
                was_blocked = true;
            elseif e.timestamp > best_step
                best_step = e.timestamp;
                Z = e.z_ref;
                src_id = e.source_id;
                z_ok = zref_usable(e);   % OD2b B3: the label, not the geometry
            end
        end
    end

    if best_step >= 0
        if ~z_ok, r = NaN; return; end   % OD2b B3: z_ref labelled empty / undecided -> undefined
        r = marginal_of_bounded_quantity(Z, src_id, sym, results.scenario.symbols);
        return;
    end
    if was_blocked
        r = 0;
        return;
    end

    % No incoming edge: fall back to the symbol's own native uncertainty.
    for k = 1:numel(results.scenario.uncertainties)
        u = results.scenario.uncertainties(k);
        if strcmp(u.symbol, sym)
            r = marginal_of_bounded_quantity(u.Z, sym, sym, results.scenario.symbols);
            return;
        end
    end
    r = NaN;     % OD2 F8: an absent symbol has no extent -- undefined, not 0
end


function r = marginal_of_bounded_quantity(Z, src_id, sym, symbols)
    r = 0;
    G = get_G(Z);
    [A0, b0] = get_Ab(Z); od2b_f32_census('certified_extent_lp:74', A0, b0); % OD2b census (no-op by default)
    if isempty(G) || size(G, 2) == 0 || all(G(:) == 0)
        return;
    end
    n_global = numel(symbols);
    nr = size(G, 1);

    if nr == n_global
        % Global set: the bounded quantity is the edge source at its global row.
        q = find(strcmp(symbols, src_id), 1);
        if isempty(q), q = find(strcmp(symbols, sym), 1); end
    else
        % Projected [source, target] view: bounded quantity is local row 1.
        q = 1;
    end
    if isempty(q) || q > nr
        r = NaN;  % OD2 F8: the bounded quantity's row is not found -- undefined
        return;
    end

    [A, b] = get_Ab(Z);
    cz_assert_rows(A, 'src/trace/certified_extent_lp.m:99');   % OD2b B4: unreached on v2, unfixed by design; loud if an m x 0 block arrives
    if ~isempty(A) && any(A(:) ~= 0)
        r = mmscore.adapt.lpMarginalRaw(G, A, b, q) / 2;   % half-width, RQ1 convention (iFS support)
    else
        r = sum(abs(G(q, :)));                    % exact closed form
    end
    if r ~= 0 && abs(r) < 1e-12, od2b_census('F33:certified_extent_lp:101', 'snapped %.17g', r); end % OD2b census (no-op by default)
    if abs(r) < 1e-12, r = 0; end                 % normalize -0
end


function G = get_G(Z)
    if isa(Z, 'conZonotope') || isa(Z, 'zonotope')
        try, G = Z.G; catch, try, G = Z.Z.G; catch, G = []; end; end
    elseif isstruct(Z) && isfield(Z, 'G')
        G = Z.G;
    else
        G = [];
    end
end


function [A, b] = get_Ab(Z)
    A = []; b = [];
    if isa(Z, 'conZonotope')
        try, A = Z.A; b = Z.b; catch, end
    elseif isstruct(Z)
        if isfield(Z, 'A'), A = Z.A; end
        if isfield(Z, 'b'), b = Z.b; end
    end
end
