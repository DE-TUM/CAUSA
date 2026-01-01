function r = edge_radius(results, sym)
%EDGE_RADIUS  Canonical L1 radius of a dimension after a pipeline run.
%
%   r = edge_radius(results, sym)
%
%   Reads the LATEST non-blocked incoming edge's z_ref generator mass for
%   dimension sym. Semantics (shared by repair, evaluation, and tests —
%   previously duplicated as local get_l1 helpers in six files):
%
%     1. Latest (highest timestamp) non-blocked incoming edge wins.
%     2. If every incoming edge is blocked, the dimension receives nothing:
%        r = 0.
%     3. If the dimension has no incoming edges at all, fall back to its
%        native uncertainty from the scenario.
%
%   INPUTS
%     results : struct from run_mms_scenario / run_scenario_direct
%               (fields .graph.edges, .scenario.uncertainties)
%     sym     : dimension name (char)
%
%   OUTPUT
%     r       : L1 generator mass (sum|G| over the relevant rows)

    r = 0;
    best_step = -1;
    was_blocked = false;
    for k = 1:numel(results.graph.edges)
        e = results.graph.edges{k};
        if strcmp(e.target_id, sym)
            if e.blocked
                was_blocked = true;
            elseif e.timestamp > best_step
                best_step = e.timestamp;
                if zref_usable(e), r = generator_mass(e.z_ref.G); else, r = NaN; end   % OD2b B3: the label, not the geometry
            end
        end
    end
    if best_step >= 0, return; end
    if was_blocked, r = 0; return; end

    % No incoming edges: native uncertainty.
    for k = 1:numel(results.scenario.uncertainties)
        u = results.scenario.uncertainties(k);
        if strcmp(u.symbol, sym)
            r = generator_mass(u.Z.G);
            return;
        end
    end
end


function m = generator_mass(G)
    if size(G, 1) == 1
        m = sum(abs(G));
    else
        m = sum(abs(G(:)));
    end
end
