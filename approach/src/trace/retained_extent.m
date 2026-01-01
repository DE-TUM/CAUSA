function [r, info] = retained_extent(results, sym)
%RETAINED_EXTENT  rho_e for a SYMBOL: the worst case over its incoming edges.
%
%   [r, info] = retained_extent(results, sym)
%
%   THE RETAINED READING (pass 1). Reads the gate's own per-edge quantity
%   (edge.scope_magnitude.exact, see scope_magnitude) and aggregates it over the
%   non-blocked edges into SYM by taking the MAXIMUM. Nothing is recomputed here.
%
%   Each per-edge magnitude is the target row of F*G computed from the SOURCE's
%   ACCUMULATED state, i.e. read from live state AFTER writeback. Contrast
%   delivered_extent, which returns r_e -- the ARRIVING reading: the all-path
%   compound image reconstructed from the ROOTS, BEFORE writeback clips it.
%   The two aggregate different objects over different scopes, so NEITHER BOUNDS
%   THE OTHER: rho_e > r_e on 12 of 54 scoped parts, and that is not a
%   writeback-monotonicity violation. paper/icsa2027/RESULTS.md RQ1.
%
%   Renamed from arriving_extent, which inverted the paper's vocabulary. A
%   deprecated wrapper of the old name forwards here.
%
%   WHY MAX, NOT LATEST (SEMANTICS.md §7.3). A bound on the retained magnitude
%   is a worst case. The alternative, inherited from certified_extent_lp.m:39-50,
%   is the "latest non-blocked incoming edge" -- highest timestamp, which is
%   emission order, which is relation order in the JSON. That is reasonable for
%   harvesting one propagated set and indefensible for an enforcement decision:
%   reordering two relations in the corpus file would flip the verdict without
%   changing the model.
%
%   Recorded consequence: deltaiot/SNR_m4_gw has two incoming edges, SNR_m2_m4
%   delivering 0.596491 and SNR_m6_m4 delivering 0 (a phantom -- L1 says 0.596491
%   arrives, the constraint set says nothing does). The latest is the phantom, so
%   the old convention gave 0 and this one gives 0.596491.
%
%   OUTPUTS
%     r    : max rho_e over non-blocked incoming edges. 0 when SYM has none.
%            NaN when every such edge lacks a recorded magnitude (a graph
%            produced before scope_magnitude existed) -- distinguishable from a
%            genuine 0.
%     info : struct with .n_edges, .argmax_source, .per_edge (source, exact,
%            naive, passthrough), .naive_at_argmax, and .latest (what the old
%            convention would have returned), so a caller can report the delta.

    r = 0;
    info = struct('n_edges', 0, 'argmax_source', '', 'naive_at_argmax', NaN, ...
                  'latest', NaN, 'per_edge', struct('source', {}, 'exact', {}, ...
                  'naive', {}, 'passthrough', {}), 'status', 'ok');

    best      = -inf;
    best_ts   = -inf;
    any_mag   = false;

    for k = 1:numel(results.graph.edges)
        e = results.graph.edges{k};
        if ~strcmp(e.target_id, sym) || e.blocked, continue; end
        info.n_edges = info.n_edges + 1;

        if ~isfield(e, 'scope_magnitude') || isempty(e.scope_magnitude) ...
                || ~isfield(e.scope_magnitude, 'exact')
            continue;
        end
        m = e.scope_magnitude;
        if isnan(m.exact)
            % OD2b §1.3: an edge whose magnitude is UNDEFINED (empty set, LP
            % error, shape mismatch) makes rho~_e undefined -- taking the max of
            % the other edges would turn an undefined reading into a number.
            % An edge with no magnitude recorded (no row) keeps the skip.
            if isfield(m, 'status') && any(strcmp(m.status, {'empty', 'lp_error', 'shape_mismatch'}))
                r = NaN; info.status = undecided_relabel(results, sym, m.status);
                return;
            end
            od2b_census('R13:retained_extent:62', 'edge %s -> %s: NaN magnitude skipped', e.source_id, sym);
            continue;
        end
        any_mag = true;

        pt = false;
        if isfield(m, 'passthrough'), pt = m.passthrough; end
        info.per_edge(end+1) = struct('source', e.source_id, 'exact', m.exact, ...
                                      'naive', m.naive, 'passthrough', pt); %#ok<AGROW>

        if m.exact > best
            best = m.exact;
            info.argmax_source   = e.source_id;
            info.naive_at_argmax = m.naive;
        end
        if e.timestamp > best_ts
            best_ts     = e.timestamp;
            info.latest = m.exact;      % what the old convention would return
        end
    end

    if info.n_edges == 0
        r = 0;
        return;
    end
    if ~any_mag
        r = NaN;                        % edges exist but carry no magnitude
        return;
    end
    r = best;
    if abs(r) < 1e-12 && r ~= 0                                       % OD2b census (no-op by default)
        od2b_census('F33:retained_extent:90', 'sym=%s snapped %.17g', sym, r);
    end
    if abs(r) < 1e-12, r = 0; end
end
