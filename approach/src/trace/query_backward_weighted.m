function [sources, paths, weights, attrib_inputs, path_rows] = query_backward_weighted(results, target_id)
%   [.., path_rows] (5th output, READ-ONLY ACCESSOR) exposes the PER-PATH
%   compound rows the traversal already computed, grouped by source:
%
%       path_rows(i).source    source name
%       path_rows(i).rows      cell of 1 x p_s row vectors, one per path,
%                              each being (F_p * G_s)(d, :) over that source's
%                              own generator columns -- exactly gain_row below
%       path_rows(i).path_idx  index into `paths` for each row
%
%   These are the rows BEFORE combine_at_merge intersects or sums them, so a
%   caller can reconstruct the exact coherent contribution (one xi satisfying
%   every path relation simultaneously) and compare it against the intersection
%   value the rule adopts -- SEMANTICS.md §3's "conservative, never under".
%
%   It computes NOTHING NEW: it copies gain_row, which is built at :196
%   regardless, and reads `owner`, which already maps path -> source. No
%   computed value changes and no control flow depends on it. Requesting it is
%   optional, so every existing 1-4 output call site is untouched. Nothing in
%   src/ or phase2-gate/ requests it; it exists for
%   experiments/independent_attribution.m.
%   [.., attrib_inputs] (MMSCORE addition) exposes the EXACT inputs handed to
%   compute_attribution_lp — struct(G, A, b, col_groups, d, sources) — so an
%   independent oracle (mmscore.eval.mcAttribution) measures the same quantity on
%   the same constrained set. Does not change the attribution computation.
%QUERY_BACKWARD_WEIGHTED  Backward query with exact attribution weights.
%
%   [sources, paths, weights] = query_backward_weighted(results, target_id)
%
%   Extends query_backward with quantified, ordered attribution.  For each
%   backward-reachable source, forward-propagates the source's generators
%   through the F matrices along the path and computes attribution at the
%   target dimension.
%
%   AUTO-DISPATCH:
%     Unconstrained sets (A = []): uses per-column L1 mass (exact, cheap).
%     Constrained sets (A ~= []):  uses LP to compute exact contribution
%       range, accounting for coupling between generator coefficients.
%
%   Both modes are exact for their respective set types.
%
%   INPUTS
%     results   — struct from run_mms_forest (needs .graph, .scenario,
%                 .trace_model)
%     target_id — string, the element to query (e.g. 'T_room')
%
%   OUTPUTS
%     sources — cell array of DISTINCT source names, first-appearance order.
%               NOT the same as query_backward's first output, which carries
%               one entry per path: a source reached along several paths is
%               listed here ONCE, because one physical source is one
%               contribution. sources and weights are parallel; PATHS IS NOT
%               PARALLEL TO EITHER — it is still per path, and each source's
%               own paths are on weights(i).path.
%     paths   — cell array of path cell arrays, one per backward path (same
%               as query_backward). numel(paths) >= numel(sources).
%     weights — struct array, one entry per source, with fields:
%                 .source      — source name
%                 .weight_raw  — attribution half-width (absolute), combined
%                                over all of this source's paths per
%                                SEMANTICS.md §2/§6: coherent sum within one
%                                relation, intersection across relations
%                 .weight_pct  — as percentage of total
%                 .rank        — rank (1 = largest contributor)
%                 .path        — this source's paths (cell of node-id cells)
%                 .path_id     — the relation-id sequence of each of those
%                                paths, index-aligned with .path
%                 .n_paths     — numel(.path)
%                 .eq_parse_fallbacks — how many hops on this query carried an
%                                expression that could NOT be canonicalised
%                                into an equation (inequalities, prose on
%                                identity relations, non-linear terms). Each
%                                such hop can only INTERSECT. That is the one
%                                remaining way this rule can under-estimate:
%                                if an unparseable relation is really a split
%                                equation, its slots are intersected where
%                                they should sum. The count is the exposure.
%                 .paths_agree — true when this source's per-path gain rows
%                                coincide, i.e. the intersection is EXACT;
%                                false means the rule is conservative here
%                                and the disagreement is itself an
%                                inconsistency signal (SEMANTICS.md §3)
%                 .mode        — 'exact_unconstrained', 'exact_lp',
%                                 'approx_l1_no_lp' (LP unavailable, see
%                                 compute_attribution_lp),
%                                 'exact_unconstrained_but_dim_coupled'
%                                 (per-dimension exactness scoping, Q6,
%                                 caught coupling the coarser
%                                 has_constraints check missed — rare), or
%                                 'undefined_nonaffine_path' (the source's
%                                 backward path crosses a relation skipped
%                                 from the forest as non-affine)
    % Step 1: binary backward query. Its entries are PER PATH: a source
    % reached along several paths appears once per path. Grouping them into
    % one physical source is this function's job (Step 4).
    [pp_sources, paths, pp_relations] = query_backward(results.graph, target_id);

    if isempty(pp_sources)
        sources = {};
        weights = struct('source', {}, 'weight_raw', {}, 'weight_pct', {}, ...
                         'rank', {}, 'mode', {});
        attrib_inputs = struct('G', [], 'A', [], 'b', [], 'col_groups', {{}}, 'd', [], 'sources', {{}});
        path_rows = struct('source', {}, 'rows', {}, 'path_idx', {});
        return;
    end

    % Step 2: find target dimension row index
    d = find(strcmp(results.scenario.symbols, target_id), 1);
    if isempty(d)
        warning('query_backward_weighted: target "%s" not in scenario symbols.', target_id);
        sources = {};
        weights = struct('source', {}, 'weight_raw', {}, 'weight_pct', {}, ...
                         'rank', {}, 'mode', {});
        attrib_inputs = struct('G', [], 'A', [], 'b', [], 'col_groups', {{}}, 'd', [], 'sources', {{}});
        path_rows = struct('source', {}, 'rows', {}, 'path_idx', {});
        return;
    end

    % Step 3: get the global trace model
    Z_global = results.trace_model(1).Z;
    G_global = Z_global.G;
    n = size(G_global, 1);

    % Detect if the global trace model is constrained
    % OD2b B4: carry the rows whenever ANY row constrains -- including 0 = b ~= 0,
    % which an all-zero test dropped, so delivered_extent's empty check never saw it
    has_constraints = size(Z_global.A, 1) > 0 && (any(Z_global.A(:) ~= 0) || any(Z_global.b(:) ~= 0));
    A_global = Z_global.A;
    b_global = Z_global.b;

    % ------------------------------------------------------------------ %
    % Step 4: GROUP THE PATH ENTRIES BY SOURCE.
    %   One physical source is one attributed contribution, however many
    %   paths carry it. Previously each (source, path) entry got its own
    %   disjoint column block, so one physical xi entered the LP twice and
    %   could take its extreme value independently in each copy; the source
    %   was then reported twice and the two halves summed. On the diamond
    %   that gave 24 where the truth is 12 (SEMANTICS.md §2).
    % ------------------------------------------------------------------ %
    sources = unique_stable(pp_sources);
    ns      = numel(sources);
    owner   = zeros(1, numel(pp_sources));
    for i = 1:numel(pp_sources)
        owner(i) = find(strcmp(sources, pp_sources{i}), 1);
    end

    % Step 5: per-path compound map and exactness flag.
    n_paths   = numel(paths);
    gain_row  = cell(1, n_paths);   % (F_p G_s)(d, :) over the source's columns
    path_ok   = true(1, n_paths);
    src_cols  = cell(1, ns);        % this source's columns in the COMBINED matrix
    src_range = cell(1, ns);        % ... and in the global generator matrix

    col_cursor = 0;
    for si = 1:ns
        idx = find(strcmp(results.scenario.symbols, sources{si}), 1);
        if isempty(idx)
            src_cols{si} = []; src_range{si} = [];
            continue;
        end
        cr = results.scenario.col_ranges{idx};
        if cr(2) < cr(1)
            src_cols{si} = []; src_range{si} = [];
            continue;
        end
        k = cr(2) - cr(1) + 1;
        src_range{si} = cr;
        src_cols{si}  = col_cursor + (1:k);
        col_cursor    = col_cursor + k;
    end

    merge_key = cell(1, n_paths);   % per path, per hop: identity of the MAP
    n_eq_fallback = 0;
    eqcache = struct('expr', {{}}, 'key', {{}});

    for i = 1:n_paths
        si = owner(i);
        if isempty(src_cols{si})
            gain_row{i} = [];
            merge_key{i} = {};
            continue;
        end
        path = paths{i};
        rels = pp_relations{i};
        merge_key{i} = cell(1, numel(path) - 1);

        F_compound = eye(n);
        for step = 1:numel(path)-1
            rid = '';
            if numel(rels) >= step, rid = rels{step}; end
            [F_edge, is_forest_edge] = find_edge_transform( ...
                results.graph, path{step}, path{step+1}, rid, ...
                results.scenario.symbols);
            if ~is_forest_edge
                path_ok(i) = false;
            end
            F_compound = F_edge * F_compound;

            % Identity of the MAP this hop belongs to (see header):
            %   expression that canonicalises -> its equation key;
            %   expression present but unparseable -> unique, so it can only
            %       intersect, and counted;
            %   no expression at all -> the relation id (hand-built graphs,
            %       where one relation is one whole equation).
            expr = edge_expression(results.graph, path{step}, path{step+1}, rid);
            if isempty(expr)
                merge_key{i}{step} = ['rel:' rid];
            else
                [ekey, eok, eqcache] = cached_equation_key(expr, eqcache);
                if eok
                    merge_key{i}{step} = ['eq:' ekey];
                else
                    merge_key{i}{step} = sprintf('unparsed:%d:%d', i, step);
                    n_eq_fallback = n_eq_fallback + 1;
                end
            end
        end

        cr = src_range{si};
        gain_row{i} = F_compound(d, :) * G_global(:, cr(1):cr(2));
    end

    % Step 6: build the combined matrices — ONE column block per source, so
    % every physical xi appears exactly once (compute_attribution_lp checks).
    %   P1 — THE CONSTRAINT BLOCK KEEPS ITS COMPLETE VARIABLE SUPPORT.
    %
    %   This used to compact the columns to just the cone's sources and copy
    %   A_global's matching column blocks into that narrow matrix, while
    %   passing b_global through unchanged. Any constraint row whose support
    %   lay OUTSIDE the cone then survived as an all-zero row with a live
    %   right-hand side -- literally 0*xi = 30 on v1 brake_caliper/c_max --
    %   which makes the whole feasible set empty and drove every source of
    %   that part to a reported attribution of 0.
    %
    %   The projection bought nothing: the LP already optimises over the full
    %   xi vector and SELECTS THE SOURCE IN THE OBJECTIVE, not by deleting
    %   columns. So keep the global column space, map each source to its own
    %   global range, and hand the constraint matrix over untouched. Columns
    %   owned by no cone source remain free variables that the constraints
    %   may bind -- which is exactly what they are.
    %
    %   Note what is NOT done here: a contradictory row is never deleted to
    %   make the set feasible. If the ORIGINAL full set is empty, that is a
    %   fact about the model and compute_attribution_lp reports it as
    %   undefined (P2).
    total_cols = size(G_global, 2);
    col_groups = cell(1, ns);
    for si = 1:ns
        if isempty(src_range{si})
            col_groups{si} = [];
            continue;
        end
        cr = src_range{si};
        col_groups{si} = cr(1):cr(2);      % GLOBAL coordinates, consistently
    end
    all_A_cols = A_global;                 % complete support, untruncated

    % ------------------------------------------------------------------ %
    % Step 7: combine each source's paths AT THE NODE WHERE THEY MERGE.
    %
    %   Two paths are additive PARTS of one map when they come together
    %   through the same relation by DIFFERENT argument slots. Two paths that
    %   reach the same node by DIFFERENT relations are separate
    %   DETERMINATIONS of it and combine by intersection (SEMANTICS.md §2/§6).
    %
    %   That classification belongs at the MERGE NODE, not at the final edge.
    %   The merge is wherever the paths first come together, and anything
    %   after it is a shared suffix that both branches pass through alike:
    %
    %       s -> a --\                                s -> a -> x -> d
    %                 >-- [x = a + b] -> x -> d        s -> b -> x -> d
    %       s -> b --/
    %
    %   Both paths end with the SAME final edge (x -> d), so a final-edge
    %   rule sees one relation and one predecessor, concludes the paths are
    %   one determination diverging upstream, and intersects them: 8 where
    %   the truth is 4*(2+3) = 20. The merge it had to classify happened at
    %   x, one hop earlier. The shared suffix is a common linear factor; it
    %   scales the sum, it does not turn the sum into a conjunction.
    %
    %   combine_at_merge therefore finds the longest common suffix, groups
    %   the edges entering the merge node by relation and predecessor, and
    %   RECURSES into any group whose paths share that edge too — those
    %   diverge further upstream and have their own, earlier merge. Nested
    %   fan-ins resolve innermost-first. satellite/SOC_min is the case that
    %   needs the recursion to stop rather than sum: its two paths share the
    %   final edge AND the predecessor, but reach it by the parallel
    %   relations CR9 and CR10, so they are determinations and intersect.
    % ------------------------------------------------------------------ %
    ROW_TOL   = 1e-12;
    part_rows = cell(1, ns);        % per source: cell of rows to INTERSECT
    for si = 1:ns
        mine = find(owner == si);
        if isempty(src_cols{si}) || isempty(mine)
            part_rows{si} = {};
            continue;
        end
        part_rows{si} = combine_at_merge(mine, paths, pp_relations, merge_key, ...
                                         gain_row, numel(src_cols{si}), 0);
    end

    % READ-ONLY ACCESSOR (5th output). Copies gain_row, grouped by source, so a
    % caller can see the per-path rows BEFORE they are intersected or summed.
    % Nothing below reads path_rows and no computed value depends on it.
    path_rows = struct('source', {}, 'rows', {}, 'path_idx', {});
    for si = 1:ns
        mine_i = find(owner == si);
        path_rows(si) = struct('source', sources{si}, ...
                               'rows',   {gain_row(mine_i)}, ...
                               'path_idx', mine_i); %#ok<AGROW>
    end

    % One attribution solve per partition slot. Each solve sees each physical
    % xi once; a source with fewer partitions simply does not take part in
    % the later slots (its interval is not intersected with anything).
    n_slots = 0;
    for si = 1:ns, n_slots = max(n_slots, numel(part_rows{si})); end

    lo_k = nan(n_slots, ns);
    hi_k = nan(n_slots, ns);
    st_k = zeros(n_slots, ns, 'int8');   % P2 status, per slot per source
    mode = 'exact_unconstrained';
    G_first = zeros(n, total_cols);

    for k = 1:n_slots
        Gk = zeros(n, total_cols);
        for si = 1:ns
            if numel(part_rows{si}) >= k
                Gk(d, col_groups{si}) = part_rows{si}{k};   % P1: global cols
            end
        end
        if k == 1, G_first = Gk; end
        if has_constraints
            [~, ~, mode_k, dlo, dhi, st] = compute_attribution_lp(Gk, all_A_cols, b_global, col_groups);
        else
            [~, ~, mode_k, dlo, dhi, st] = compute_attribution_lp(Gk, [], [], col_groups);
        end
        mode = mode_k;
        lo_k(k, :) = dlo(d, :);
        hi_k(k, :) = dhi(d, :);
        st_k(k, :) = st(d, :);
    end

    % ================= P3: a_e(s) IS QUANTITY A =================
    % a_e(s) = hw{ g_{e,s} . xi_s : xi in Xi_e } -- the objective masked to the
    % source's own columns, over the element's ONE shared feasible set. That is
    % what SEMANTICS.md 4 defines, what the paper's text describes, and what
    % paper/icsa2027/SEMANTIC_DECISION_P3.md selected. It is slot 1: the compound
    % row the reconstruction produced, with every source's columns appearing
    % exactly once.
    %
    % WHAT THIS REPLACES. The per-partition images used to be INTERSECTED across
    % slots -- quantity B. B is not a decomposition of r_e:
    %   * its value need not be attained by any feasible xi, because each slot's
    %     interval is computed independently and a point in the intersection is
    %     only one that EVERY path could have produced separately;
    %   * its sum can fall BELOW the quantity it claims to decompose, which
    %     violates subadditivity r_e <= sum_s a_e(s) over a shared feasible set.
    % Measured: v1 satellite/SOC_min had P_solar = 0 under B and sum 4.999999987
    % against r_e = 5.93099999 -- the single F2 violation in 217 rows.
    %
    % B IS KEPT, AS A DIAGNOSTIC, UNDER ITS OWN NAME. b_e_intersection and
    % empty_intersection are still reported; they are never a_e and are never
    % ranked. An empty intersection means "these determinations do not overlap
    % under the current reconstruction" and is a flag to investigate, nothing
    % stronger -- see the qualification in SEMANTIC_DECISION_P3.md.
    raw_per_source = zeros(1, ns);
    src_status     = zeros(1, ns, 'int8');
    empty_isect    = false(1, ns);
    agree          = true(1, ns);
    b_isect        = zeros(1, ns);     % quantity B, diagnostic only
    for si = 1:ns
        np = numel(part_rows{si});
        if np == 0
            % No generator columns reach this row: a genuine zero, not an
            % unavailable value.
            raw_per_source(si) = 0;
            b_isect(si)        = 0;
            continue;
        end

        % ---- a_e: quantity A, slot 1, the shared feasible set ----
        if st_k(1, si) ~= 0 || isnan(lo_k(1, si)) || isnan(hi_k(1, si))
            raw_per_source(si) = NaN;
            src_status(si)     = st_k(1, si);
            if src_status(si) == 0, src_status(si) = int8(2); end
        else
            raw_per_source(si) = (hi_k(1, si) - lo_k(1, si)) / 2;
        end

        % ---- b_e_intersection: quantity B, diagnostic ----
        % P2 still applies to it: an undefined slot must not be silently
        % skipped by MATLAB's NaN-omitting max/min.
        sl_st = st_k(1:np, si);
        if any(sl_st ~= 0) || any(isnan(lo_k(1:np, si))) || any(isnan(hi_k(1:np, si)))
            b_isect(si) = NaN;
        else
            lo = max(lo_k(1:np, si));
            hi = min(hi_k(1:np, si));
            if hi < lo
                b_isect(si)     = 0;
                empty_isect(si) = true;
            else
                b_isect(si) = (hi - lo) / 2;
            end
        end

        for q = 2:np
            if ~isequal(size(part_rows{si}{q}), size(part_rows{si}{1})) || ...
               any(abs(part_rows{si}{q} - part_rows{si}{1}) > 1e-12)
                agree(si) = false;
            end
        end
    end

    % MMSCORE: expose the exact LP inputs for the independent MC oracle.
    % NOTE: G alone no longer determines the answer for a source with more
    % than one partition — those are intersected, not read off one matrix —
    % so partition_rows is exposed alongside it.
    if has_constraints
        attrib_inputs = struct('G', G_first, 'A', all_A_cols, 'b', b_global, ...
            'col_groups', {col_groups}, 'd', d, 'sources', {sources}, ...
            'partition_rows', {part_rows});
    else
        attrib_inputs = struct('G', G_first, 'A', [], 'b', [], ...
            'col_groups', {col_groups}, 'd', d, 'sources', {sources}, ...
            'partition_rows', {part_rows});
    end

    % OD2 F5: a source with a non-affine path is undefined BEFORE the total
    % and the ranks are formed -- otherwise its stale number entered every
    % other source's weight_pct and took a rank.
    for si = 1:ns
        if ~all(path_ok(owner == si)), raw_per_source(si) = NaN; end
    end
    total = sum(raw_per_source);      % NaN if any source is undefined -> every pct NaN

    % Step 8: build output struct — one entry per PHYSICAL SOURCE.
    weights = repmat(struct('source', '', 'weight_raw', 0, ...
        'weight_pct', 0, 'rank', 0, 'mode', '', 'zero_contribution', false, ...
        'path', {{}}, 'path_id', {{}}, 'n_paths', 0, 'paths_agree', true, ...
        'eq_parse_fallbacks', 0, 'status', int8(0), ...
        'empty_intersection', false, 'b_e_intersection', 0, ...
        'path_agreement', ''), 1, ns);

    dim_is_exact = is_dimension_exact(results, target_id);

    for si = 1:ns
        mine = find(owner == si);
        weights(si).source      = sources{si};
        weights(si).weight_raw  = raw_per_source(si);
        if total > 0
            weights(si).weight_pct = raw_per_source(si) / total * 100;
        else
            weights(si).weight_pct = NaN;
        end
        weights(si).mode        = mode;
        weights(si).zero_contribution = (total > 0) && (raw_per_source(si) == 0);
        weights(si).path        = paths(mine);
        weights(si).path_id     = pp_relations(mine);
        weights(si).n_paths     = numel(mine);
        weights(si).paths_agree = agree(si);
        weights(si).eq_parse_fallbacks = n_eq_fallback;
        weights(si).status = src_status(si);
        weights(si).empty_intersection = empty_isect(si);
        % quantity B, diagnostic only -- never a_e, never ranked
        weights(si).b_e_intersection = b_isect(si);
        if empty_isect(si)
            weights(si).path_agreement = 'empty';
        elseif ~isnan(b_isect(si)) && ~isnan(raw_per_source(si)) && ...
                b_isect(si) < raw_per_source(si) - 1e-12*max(1,abs(raw_per_source(si)))
            weights(si).path_agreement = 'narrowed';
        else
            weights(si).path_agreement = 'agree';
        end
        if src_status(si) == 1
            weights(si).mode = 'undefined_infeasible_set';
            weights(si).zero_contribution = false;
        elseif src_status(si) == 2
            weights(si).mode = 'undefined_solver_failure';
            weights(si).zero_contribution = false;
        elseif src_status(si) == 3
            weights(si).mode = 'approx_l1_no_lp';
        end

        % A path crossing a skipped/non-affine relation has no well-defined
        % exact attribution: overwrite the computed (silently-wrong) values
        % with an explicit undefined marker instead. One bad path taints the
        % source, because the source's value is now a combination over paths.
        if ~all(path_ok(mine))
            weights(si).mode = 'undefined_nonaffine_path';
            weights(si).weight_raw = NaN;
            weights(si).weight_pct = NaN;
            weights(si).zero_contribution = false;
        elseif ~dim_is_exact && strcmp(weights(si).mode, 'exact_unconstrained')
            % Dimension exactness scoping (Q6), as before.
            weights(si).mode = 'exact_unconstrained_but_dim_coupled';
        end
    end

    % Assign ranks (1 = largest).
    %
    % P2: an UNDEFINED value must not take a rank. MATLAB sorts NaN last in
    % 'descend', so without this an undefined source would silently be handed
    % the worst rank and would then read as "measured, and smallest" to every
    % downstream ranking comparison.
    defined = ~isnan(raw_per_source);
    idx_def = find(defined);
    [~, ord] = sort(raw_per_source(idx_def), 'descend');
    for r = 1:numel(ord)
        weights(idx_def(ord(r))).rank = r;
    end
    for si = find(~defined)
        weights(si).rank = NaN;
    end
end


function u = unique_stable(c)
%UNIQUE_STABLE  Distinct entries of a cellstr in first-appearance order.
%   Order matters: it keeps the reported source order (and therefore the
%   committed corpus's results) unchanged wherever nothing reconverges.
    u = {};
    for i = 1:numel(c)
        if ~any(strcmp(u, c{i}))
            u{end+1} = c{i}; %#ok<AGROW>
        end
    end
end


function [F, is_forest_edge] = find_edge_transform(graph, from_id, to_id, rid, symbols)
%   RID (optional) is the relation the traversal actually used for this hop.
%   Matching on it as well as on the endpoints picks the right edge when two
%   PARALLEL relations join the same node pair; matching on endpoints alone
%   silently returns whichever comes first in graph.edges.
%
%   SPEC-BOUND PASS-THROUGH. A `constraint_based` edge is a BOUND, not a
%   transfer, so build_relation_dispatch.m:164 leaves it at F = I. That is
%   correct for propagation and fatal for attribution, which composes the
%   same F: with the last hop at identity, F_compound's row at the certified
%   part is the identity row and every source's gain there is exactly zero.
%   27 of 28 certified parts on the rebuilt corpus (26 of 28 committed) are
%   reached ONLY through such edges, so attribution to a certified part was
%   structurally zero — which is what src/eval/inject_physics_F.m was
%   hand-patching with entries like 'P_useful','P_min', 1.0.
%
%   A spec bound is a scale on the bounded quantity (SEMANTICS.md §1 pairs
%   them: c_max/g_bridge, d_brake_max/d_safe, ...), and the two move 1:1, so
%   the attribution transform across the edge is the pass-through, 1. This
%   substitution is made HERE, in attribution only — propagation, writeback
%   and the propagated sets are untouched — and only when the edge carries no
%   cross term of its own, so a graph that has already been through
%   inject_physics_F is left exactly as it was.
%FIND_EDGE_TRANSFORM  Find the F matrix for an edge in the trace graph, and
%   report whether it's usable for exact attribution. Edges from
%   run_mms_forest.m always carry induced_by.kind, either
%   'backward_induced_update' (real forest edge) or 'forward_upr' (identity
%   placeholder for a skipped/non-affine relation). Hand-built synthetic
%   graphs (see test_weighted_query.m) don't set induced_by at all — those
%   are exact by construction, so absence of the field defaults to TRUE.
%   Only an EXPLICIT 'forward_upr' marks a path as non-exact.
    if nargin < 4, rid = ''; end
    if nargin < 5, symbols = {}; end
    F = [];
    is_forest_edge = true;
    for k = 1:numel(graph.edges)
        e = graph.edges{k};
        if strcmp(e.source_id, from_id) && strcmp(e.target_id, to_id) && ...
                edge_matches_relation(e, k, rid)
            F = e.transform_F;
            if isfield(e, 'induced_by') && isfield(e.induced_by, 'kind') && ...
                    strcmp(e.induced_by.kind, 'forward_upr')
                is_forest_edge = false;
            end
            F = spec_bound_passthrough(F, e, from_id, to_id, symbols);
            return;
        end
    end
    if isempty(F)
        F = eye(size(graph.edges{1}.transform_F, 1));
    end
end


function tf = edge_matches_relation(e, idx, rid)
%EDGE_MATCHES_RELATION  True if E is the edge the traversal meant.
%   An empty RID means the caller did not track relations, so endpoints are
%   the only available identity and every candidate matches — the historical
%   behaviour. The synthetic '#k' ids query_backward mints for graphs without
%   relation ids compare against the edge's own position.
    if isempty(rid)
        tf = true;
        return;
    end
    if isfield(e, 'relation_id') && ~isempty(e.relation_id)
        tf = strcmp(e.relation_id, rid);
        return;
    end
    if isfield(e, 'induced_by') && isstruct(e.induced_by) && ...
            isfield(e.induced_by, 'relation_id') && ~isempty(e.induced_by.relation_id)
        tf = strcmp(e.induced_by.relation_id, rid);
        return;
    end
    tf = strcmp(rid, sprintf('#%d', idx));
end

function tf = is_dimension_exact(results, target_id)
%IS_DIMENSION_EXACT  True if target_id's per-column L1 attribution is exact
%   under the dimension-level exactness scoping (Q6 follow-up; no
%   sweep-added constraint touches its generators).
%   Synthetic/hand-built graphs (see test_weighted_query.m) don't set
%   results.exact_dims at all -- treated as exact by construction, matching
%   the "all unconstrained" assumption those tests are built around.
d = find(strcmp(results.scenario.symbols, target_id), 1);
if isempty(d) || ~isfield(results, 'exact_dims')
    tf = true;
    return;
end
tf = results.exact_dims(d);
end

function rows = combine_at_merge(idxs, paths, rels, merge_key, gain_row, ncols, depth)
%COMBINE_AT_MERGE  Combine one source's backward paths at their merge node.
%
%   Returns a cell of gain rows that the caller must INTERSECT. A single row
%   means the paths resolved to one determination; several mean genuinely
%   independent determinations that conjunction must reconcile.
%
%   The merge node is found as the start of the paths' longest common
%   SUFFIX — everything after it is a shared tail both branches traverse
%   alike, which is a common linear factor and must not be mistaken for the
%   thing being combined. The edges ENTERING that node are then classified:
%
%   Grouping is by EQUATION, never by relation id: the corpus splits one
%   n-ary equation across several binary relations with distinct ids and the
%   same expression (brake DD1/DD2, GB1/GB2), so the relation id is not the
%   identity of the map. merge_key carries that identity per hop.
%
%     same equation, different predecessor -> argument slots of one n-ary
%       equation. Their rows SUM (SEMANTICS.md §6).
%     different equation                   -> independent determinations of
%       the merge node. Their rows are returned separately and INTERSECTED
%       (SEMANTICS.md §2).
%     same equation, same predecessor      -> these paths share the entering
%       edge too, so they diverge further upstream and have their own,
%       earlier merge. RECURSE. This is satellite/SOC_min, where both paths
%       take CR2 from SOC_post but reach SOC_post by the parallel relations
%       CR9 and CR10 — CR10 carries prose, not an equation, so it cannot
%       group with anything and they stay determinations.
%
%   Recursion terminates because every recursive call is made on a set of
%   paths sharing strictly more trailing edges than its caller, so the merge
%   node moves strictly upstream. MAX_DEPTH is belt-and-braces.
    MAX_DEPTH = 64;
    MAX_ROWS  = 64;

    if numel(idxs) == 1
        rows = {gain_row{idxs(1)}};
        return;
    end
    if depth > MAX_DEPTH
        rows = per_path_rows(idxs, gain_row);
        return;
    end

    k = common_suffix_len(idxs, paths, rels);

    % Edge entering the merge node, per path. If any path has no such edge
    % its root IS the merge node; there is no merge to classify, so fall back
    % to intersecting the paths individually (conservative, never under).
    enter_rel = cell(1, numel(idxs));
    enter_pre = cell(1, numel(idxs));
    for j = 1:numel(idxs)
        p  = idxs(j);
        np = numel(paths{p});
        ei = np - 1 - k;
        if ei < 1
            rows = per_path_rows(idxs, gain_row);
            return;
        end
        enter_rel{j} = merge_key{p}{ei};   % EQUATION identity, not relation id
        enter_pre{j} = paths{p}{ei};
    end

    rows  = {};
    urel  = unique_stable(enter_rel);
    for q = 1:numel(urel)
        in_rel = find(strcmp(enter_rel, urel{q}));
        upre   = unique_stable(enter_pre(in_rel));

        % Sum across argument slots; cross-product if a slot itself resolved
        % to several determinations (rare — it means an upstream conjunction).
        acc = {zeros(1, ncols)};
        for t = 1:numel(upre)
            slot = in_rel(strcmp(enter_pre(in_rel), upre{t}));
            sub  = combine_at_merge(idxs(slot), paths, rels, merge_key, gain_row, ncols, depth + 1);
            nxt  = {};
            for x = 1:numel(acc)
                for y = 1:numel(sub)
                    if numel(nxt) >= MAX_ROWS, break; end
                    nxt{end+1} = acc{x} + sub{y}; %#ok<AGROW>
                end
            end
            acc = nxt;
        end
        rows = [rows, acc]; %#ok<AGROW>
    end
end


function rows = per_path_rows(idxs, gain_row)
    rows = cell(1, numel(idxs));
    for j = 1:numel(idxs), rows{j} = gain_row{idxs(j)}; end
end


function k = common_suffix_len(idxs, paths, rels)
%COMMON_SUFFIX_LEN  Number of trailing edges identical across all the paths.
%   Edges compare equal only if source node, relation and target node all
%   match, so two parallel relations joining the same pair are not treated as
%   a shared tail.
    k = 0;
    while true
        ref = '';
        ok  = true;
        for j = 1:numel(idxs)
            p  = idxs(j);
            np = numel(paths{p});
            ei = np - 1 - k;
            if ei < 1, ok = false; break; end
            sig = sprintf('%s|%s|%s', paths{p}{ei}, rels{p}{ei}, paths{p}{ei+1});
            if j == 1
                ref = sig;
            elseif ~strcmp(sig, ref)
                ok = false; break;
            end
        end
        if ~ok, break; end
        k = k + 1;
    end
end


function expr = edge_expression(graph, from_id, to_id, rid)
%EDGE_EXPRESSION  The authored equation text of one edge, '' if it has none.
    expr = '';
    for k = 1:numel(graph.edges)
        e = graph.edges{k};
        if strcmp(e.source_id, from_id) && strcmp(e.target_id, to_id) && ...
                edge_matches_relation(e, k, rid)
            if isfield(e, 'expression'), expr = e.expression; end
            return;
        end
    end
end


function [key, ok, cache] = cached_equation_key(expr, cache)
%CACHED_EQUATION_KEY  equation_key with memoisation.
%   The same expression appears on every edge of a split equation and on
%   every path through it, so parsing is worth caching per query.
    j = find(strcmp(cache.expr, expr), 1);
    if ~isempty(j)
        key = cache.key{j};
        ok  = ~isempty(key);
        return;
    end
    [key, ok] = equation_key(expr);
    if ~ok, key = ''; end
    cache.expr{end+1} = expr;
    cache.key{end+1}  = key;
end


function F = spec_bound_passthrough(F, e, from_id, to_id, symbols)
%SPEC_BOUND_PASSTHROUGH  Give a constraint edge its attribution transform.
%   See find_edge_transform's header for why. No-ops unless the edge really
%   is a spec bound AND carries no cross term already.
    if isempty(symbols) || isempty(F)
        return;
    end
    if ~isfield(e, 'upr_type') || ~strcmpi(e.upr_type, 'constraint_based')
        return;
    end
    si = find(strcmp(symbols, from_id), 1);
    ti = find(strcmp(symbols, to_id), 1);
    if isempty(si) || isempty(ti) || si == ti
        return;
    end
    if ti > size(F, 1) || si > size(F, 2)
        return;
    end
    if F(ti, si) ~= 0
        return;   % already carries a transfer (e.g. inject_physics_F): keep it
    end
    % A6 guard: the coefficient-1 pass-through is right only for a rule that
    % validate_rule_forms accepted (runScenario records the form on the edge).
    if ~isfield(e, 'rule_form') || isempty(e.rule_form)
        error('mmscore:rules:unvalidatedPassthrough', ...
              'spec-bound pass-through on edge %s -> %s, whose rule form was never validated', ...
              from_id, to_id);
    end
    F(ti, si) = 1;
end
