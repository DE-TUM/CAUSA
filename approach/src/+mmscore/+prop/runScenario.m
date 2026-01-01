function results = runScenario(json_path, scenario_id, options)
%MMSCORE.PROP.RUNSCENARIO  Propagate an MMS scenario on the iFS core.
%
%   Faithful port of SEAMS run_mms_scenario, with ALL freedom-path set geometry
%   routed through the iFS core:
%     - forward image  Z_new = F*Z_src+f   via  mms.rep.CZ.affineImage
%     - target refine / writeback           via  mmscore.adapt.andSelective
%     - emptiness (where needed)            via  mms.decide.isEmpty
%   NATIVE mms.rep.CZ.intersect is NEVER called on the freedom path (it
%   over-pins undeclared dimensions — Phase-0 Test B). The scoping gate,
%   attribution, trace-graph construction, coupling augmentation and results
%   schema mirror SEAMS exactly so the ported eval layer (design_freedom_kept,
%   method_*) reads them unchanged.
%
%   Data-prep that is core-agnostic (load_mms_scenario, model_aggregation,
%   build_relation_dispatch, nonaffine linearization) is reused from SEAMS; the
%   gate harness puts it on the path. z_ref sets are stored as their CORA view
%   (cora(Z_ifs)) so extract_constraints reads A,b; the marginal itself is then
%   computed by the iFS support engine via the lp_marginal_radius shim.

    if nargin < 3, options = struct(); end
    verbose        = getf(options, 'verbose', false);
    query_symbol   = getf(options, 'query_symbol', 'K_min');
    forward_symbol = getf(options, 'forward_symbol', 'T_motor');
    S              = getf(options, 'scoping_rule', scoping_rule({}));
    uncertainty_override = getf(options, 'uncertainty_override', []);
    % Pre-flight scoping consistency (opt-in). NOTE: the SEAMS branch defaults
    % this ON; MMSCORE defaults it OFF so every already-validated run stays
    % bit-identical (the checker is prediction-only and never alters the run,
    % but leaving it off guarantees zero added code path by default). Enable
    % with preflight_scoping_check=true; the two abort toggles mirror the branch.
    preflight_scoping_check   = getf(options, 'preflight_scoping_check', false);
    abort_on_scoping_conflict = getf(options, 'abort_on_scoping_conflict', false);
    abort_on_rule_conflict    = getf(options, 'abort_on_rule_conflict', false);

    model_opts = default_model_opts(struct());
    trace_model_opts = default_model_opts(struct());
    trace_model_opts.reduce = false;

    scenario = load_mms_scenario(json_path, scenario_id);
    % Every rule edge must be of a form the pass-through and the split read
    % correctly; anything else is an error here, before propagation
    % (validate_rule_forms; SUBSTITUTE_AUDIT.md A5/A6).
    scenario.rule_forms = validate_rule_forms(scenario);
    % OD2: a source_specific entry that names a non-root makes its rule
    % MALFORMED; check_allowed then reports it undefined instead of admitting.
    S = mark_malformed_rules(S, scenario);
    if ~isempty(uncertainty_override)
        scenario.uncertainties = uncertainty_override;
    end

    % Reset the post-build id counter past every id minted at scenario build,
    % so ids created during THIS run (andSelective slack, inflateRemainder)
    % cannot collide with a root factor's id, and so a run's ids depend only on
    % the scenario rather than on how many runs preceded it in this process.
    maxid = 0;
    for ui = 1:numel(scenario.uncertainties)
        if isfield(scenario.uncertainties(ui), 'gen_ids') ...
                && ~isempty(scenario.uncertainties(ui).gen_ids)
            maxid = max(maxid, max(scenario.uncertainties(ui).gen_ids));
        end
    end
    mmscore.adapt.freshIds([], maxid + 1);

    trace_models = model_aggregation(scenario.uncertainties, scenario.trace_model_def, trace_model_opts);
    models       = model_aggregation(scenario.uncertainties, scenario.model_defs, model_opts);

    % Declared source correlations (SEMANTICS.md §11) are rows on the
    % AGGREGATED sets: they span two elements, so they cannot live in either
    % element's own constraint block. Applied to the trace model they reach
    % r_e and every a_e(s), which read their A,b from trace_model(1).Z via
    % query_backward_weighted; applied to the per-model aggregates they reach
    % the propagated sets. Wholly inert when no correlation is declared.
    if isfield(scenario, 'correlation_rows') && ~isempty(scenario.correlation_rows) ...
            && isfield(scenario.correlation_rows, 'A') && size(scenario.correlation_rows.A, 1) > 0 % OD2b B4: rows, not isempty
        for mk = 1:numel(trace_models)
            trace_models(mk).Z = apply_correlations(trace_models(mk).Z, ...
                scenario.correlation_rows, scenario.col_ranges, trace_models(mk).uses_idx);
        end
        for mk = 1:numel(models)
            models(mk).Z = apply_correlations(models(mk).Z, ...
                scenario.correlation_rows, scenario.col_ranges, models(mk).uses_idx);
        end
    end

    % --- Pre-flight scoping consistency check (opt-in; mirrors SEAMS branch) ---
    % Prediction-only: computes a conflict report without touching models/graph.
    % Warn by default; abort only when the corresponding toggle is set.
    scoping_consistency = [];
    if preflight_scoping_check
        scoping_consistency = check_scoping_consistency(scenario, S, struct('model_opts', model_opts));
        if verbose && scoping_consistency.summary.num_conflicts > 0
            fprintf('[SCOPING CHECK] %d pre-flight conflict(s) detected.\n', scoping_consistency.summary.num_conflicts);
        end
        if verbose && scoping_consistency.summary.num_rule_conflicts > 0
            fprintf('[SCOPING CHECK] %d rule conflict(s) detected.\n', scoping_consistency.summary.num_rule_conflicts);
        end
        if abort_on_scoping_conflict && scoping_consistency.summary.num_conflicts > 0
            error('mmscore:runScenario:ScopingConflict', ...
                'Pre-flight scoping check found %d conflict(s).', scoping_consistency.summary.num_conflicts);
        end
        if abort_on_rule_conflict && scoping_consistency.summary.num_rule_conflicts > 0
            error('mmscore:runScenario:RuleConflict', ...
                'Pre-flight scoping check found %d rule conflict(s).', scoping_consistency.summary.num_rule_conflicts);
        end
    end

    graph = trace_graph_init();
    trace_wrapper = wrap_uncertainty(trace_models(1).Z, scenario.symbols);
    graph = trace_init_attribution(graph, trace_wrapper, scenario.symbols, scenario.col_ranges);

    G_tm = trace_models(1).Z.G; c_tm = trace_models(1).Z.c;
    A_tm = trace_models(1).Z.A; b_tm = trace_models(1).Z.b;
    p_tm = size(G_tm, 2);
    [A_tm, b_tm] = cz_norm_Ab(A_tm, b_tm, p_tm); % OD2b B4: rows, not isempty

    global_widths = zeros(numel(scenario.symbols), 1);
    for ui = 1:numel(scenario.uncertainties)
        u = scenario.uncertainties(ui);
        global_widths(u.global_row) = sum(abs(u.Z.G(u.global_row, :)));
    end
    id_pairs = scenario_id_pairs(scenario);   % v21 label post-pass: element id -> symbol for the remainder code

    step = 0;
    nrel = numel(scenario.relations);
    relation_results = repmat(struct('id','','upr_type','','source_symbol','', ...
        'target_symbol','','status','','notes','','dispatch',struct(),'result',[],'error','', ...
        'writeback_status','','cs_status',''), nrel, 1);   % OD2b C3/C6: '' when not applicable

    % --- Incremental hooks (opt-in; default path is byte-identical to before). ---
    % record_history: capture per-relation deltas so a later edited run can REUSE
    %   the clean (not-downstream-of-the-edit) relations. reuse: {dirty, hist}
    %   from the original run — a relation whose source symbol is NOT dirty is
    %   spliced from the original instead of recomputed. See mmscore.eval.incrementalReanalysis.
    record_history = getf(options, 'record_history', false);
    reuse_in = getf(options, 'reuse', []);
    do_reuse = ~isempty(reuse_in);
    if record_history, hist = cell(1, nrel); end
    % record_writeback_pairs: capture the MATCHED PAIR at every writeback event
    %   -- the incoming candidate image as it stands immediately BEFORE the
    %   target's local admissibility restriction, and the target's actual state
    %   immediately AFTER it -- together with the local admissible set and every
    %   other operand of that restriction. This is the only place the pair
    %   exists: graph.writeback keeps c and G of the result only, drops A and b,
    %   and never records either operand, so the pair is NOT recoverable from a
    %   recorded trace. Default OFF: when off, not one statement below runs and
    %   the propagation path is byte-identical (so the serial timing runs are
    %   unaffected). See experiments/rq1_intended.m.
    record_wb_pairs = getf(options, 'record_writeback_pairs', false);
    wb_pairs = {};
    n_reused = 0; n_recomp = 0;
    if do_reuse
        origHist = reuse_in.orig_history;
        % MODEL-level dirty tracking. A relation is recomputed iff its source OR
        % target model is dirty; only relations whose BOTH endpoint models are
        % clean are spliced from the original. (Symbol reachability alone is
        % wrong: a clean-source relation writing back to a model that is also
        % downstream of the edit would corrupt it.) Seed with the edited node's
        % model; each recompute marks its target model dirty (forward closure).
        nM = numel(models);
        % A model is dirty iff the edited node contributes generators to it —
        % i.e. its global row is nonzero in that model's set. This catches every
        % model the edit touches, including pure-native symbols that appear in a
        % source model without being a relation endpoint (which a
        % relation-endpoint map would miss). erow = the edited node's global row.
        erow = reuse_in.edited_row;
        dirty_models = false(1, nM);
        for k = 1:nM
            Gk = models(k).Z.G;
            if size(Gk,1) >= erow && any(Gk(erow, :) ~= 0)
                dirty_models(k) = true;
            end
        end
    end

    % ---- dependency-ordered, equation-grouped execution (see plan_execution) --
    % Relations run in dependency order, and the slots of one equation run
    % consecutively so that a single writeback per equation is safe. Set
    % MMSCORE_PER_SLOT_WRITEBACK=1 to restore declaration order and per-slot
    % writeback exactly as before.
    per_slot = strcmp(getenv('MMSCORE_PER_SLOT_WRITEBACK'), '1');
    if per_slot
        plan = struct('order', 1:nrel, 'group', 1:nrel, ...
                      'is_last', true(1, nrel), 'deferrable', false(1, nrel));
    else
        plan = plan_execution(scenario);
        if do_reuse
            error('mmscore:runScenario:ReuseWithEquationWriteback', ...
                ['Incremental reuse records one delta per relation in ' ...
                 'declaration order; equation-grouped writeback changes both ' ...
                 'the order and the number of writebacks, so a spliced delta ' ...
                 'would not correspond. Re-run without options.reuse, or set ' ...
                 'MMSCORE_PER_SLOT_WRITEBACK=1.']);
        end
    end
    eq_F = cell(1, max(plan.group)); eq_f = cell(1, max(plan.group));
    eq_rem = nan(1, max(plan.group));   % per-equation linearisation remainder

    for oi = 1:nrel
        r = plan.order(oi);
        rel = scenario.relations(r);
        src_model = models(rel.source_model_index);
        tgt_model = models(rel.target_model_index);
        relation_results(r).id = rel.id;
        relation_results(r).upr_type = rel.upr_type;
        relation_results(r).source_symbol = rel.source_symbol;
        relation_results(r).target_symbol = rel.target_symbol;

        % ---- INCREMENTAL REUSE: splice a fully-clean relation from the original ----
        % Both endpoint models clean => z_ref AND target-after are byte-identical
        % to the original; restore the recorded delta instead of recomputing.
        if do_reuse && ~dirty_models(rel.source_model_index) && ~dirty_models(rel.target_model_index)
            step = step + 1;
            h = origHist{step};
            graph = trace_graph_add_event(graph, h.ev);
            if ~isempty(h.attr_tgt)
                graph = trace_graph_update_attribution(graph, h.attr_tgt, h.attr_val);
            end
            models(h.tgt_idx).Z = h.tgt_Z_after;
            if ~isempty(h.A_add), A_tm = [A_tm; h.A_add]; b_tm = [b_tm; h.b_add]; end %#ok<AGROW>
            if ~isempty(h.wb_key)
                if ~isfield(graph, 'writeback'), graph.writeback = struct(); end
                graph.writeback.(h.wb_key) = h.wb;
            end
            relation_results(r).status = 'ok'; relation_results(r).notes = h.notes;
            relation_results(r).dispatch = h.notes; relation_results(r).result = h.ev.z_ref;
            relation_results(r).writeback_status = h.writeback_status;   % OD2b C3
            relation_results(r).cs_status = h.cs_status;                 % OD2b C6
            n_reused = n_reused + 1;
            continue;
        end
        if do_reuse
            n_recomp = n_recomp + 1;
            dirty_models(rel.target_model_index) = true;   % its writeback re-runs
        end

        try
            A_before = size(A_tm, 1);
            attr_tgt = ''; attr_val = []; wb_key_rec = '';
            assert_numeric_operands(rel, scenario);   % OD2 decision 2: text labels are never numbers
            [cs_func, F, f, notes] = build_relation_dispatch(rel, src_model.Z, tgt_model.Z, scenario.symbols, global_widths, id_pairs);
            step = step + 1;

            % ---- scoping gate (mirror propagation_wrapper step 1) ----
            G_row = F * src_model.Z.G;
            % ctx lets the gate compute the LP-exact half-width of the row that
            % actually reaches the target, under the SOURCE's coupling. G_row is
            % F * src_model.Z.G and src_model.Z is the source's accumulated
            % state, so this is the compound image. Row rule matches
            % certified_extent_lp: global set -> the target's global row;
            % projected [source, target] view -> row 2.
            % is_bound + src_row enable the spec-bound pass-through in
            % scope_magnitude (SEMANTICS.md §7.2): a constraint_based edge is a
            % lookup, not an attenuation, so r_e is the bounded quantity's own
            % arriving extent. r_e ONLY -- the propagated sets are untouched.
            is_bound = strcmp(rel.upr_type, 'constraint_based');
            rule_form = '';
            if is_bound, rule_form = rule_form_of(scenario.rule_forms, rel); end   % A5 guard
            scope_ctx = struct('A', src_model.Z.A, 'b', src_model.Z.b, ...
                               'row', target_row_in(G_row, rel.target_symbol, scenario.symbols), ...
                               'src_row', target_row_in(G_row, rel.source_symbol, scenario.symbols, 1), ...
                               'is_bound', is_bound);
            [allowed, scope_mag, rule_status] = check_allowed(rel.target_symbol, S, G_row, ...
                                                 rel.source_symbol, scope_ctx);

            declared_dims = declared_pair(rel, scenario.symbols);

            if ~allowed
                Z_new = tgt_model.Z;                        % blocked: target unchanged
                z_ref = to_conzono(Z_new);
                ev = trace_event(rel.source_symbol, rel.target_symbol, rel.upr_type, F, f, z_ref, step, true);
                ev.relation_id = rel.id;
                ev.expression  = rel.expression;
                if is_bound, ev.rule_form = rule_form; end
                ev.rule_status = rule_status;   % OD2: 'ok' | 'undefined_magnitude' | 'malformed'
                % source_symbol is REQUIRED here, not optional: a source_specific
                % rule is keyed on (source, target), so block_reason without it
                % cannot resolve the predicate check_allowed just evaluated at
                % :167 and silently reports kind = 'unknown'. SEAMS passes it
                % (instrumentation/propagation_wrapper.m:40). Test:
                % tests/test_block_reason_source_specific.m
                ev.block_reason = block_reason(rel.target_symbol, S, G_row, rel.source_symbol);
                ev.scope_magnitude = scope_mag;
                ev.z_source_refined = [];
                graph = trace_graph_add_event(graph, ev);
                was_blocked = true;
            else
                % ---- Z_new (z_ref) via iFS geometry, by dispatch mode ----
                tgt_idx = find(strcmp(scenario.symbols, rel.target_symbol), 1);
                if ~writes_back(notes.mode)   % census only: which relation the cs_func lines below belong to
                    od2b_census('cs_func:relation', '%s %s->%s', rel.id, rel.source_symbol, rel.target_symbol);
                end
                [Z_new_ifs, zst] = compute_znew(notes, cs_func, src_model.Z, tgt_model.Z, F, f, declared_dims, tgt_idx, model_ids(src_model), model_ids(tgt_model));
                relation_results(r).cs_status = zst;   % OD2b C3/C6: '' | 'ok' | 'empty' | 'solver_failed' | 'and_failed'
                z_ref = to_conzono(Z_new_ifs);              % CORA view carries c,G,A,b
                % attribution A^(k+1) = F*A^(k)
                A_old = trace_graph_get_attribution(graph, rel.source_symbol);
                if ~isempty(A_old)
                    attr_tgt = rel.target_symbol; attr_val = F * A_old;
                    graph = trace_graph_update_attribution(graph, attr_tgt, attr_val);
                end
                ev = trace_event(rel.source_symbol, rel.target_symbol, rel.upr_type, F, f, z_ref, step, false);
                ev.z_ref_status = zref_status_of(zst);   % OD2b B3: authoritative label of z_ref
                ev.relation_id = rel.id;
                ev.expression  = rel.expression;
                if is_bound, ev.rule_form = rule_form; end
                ev.scope_magnitude = scope_mag;   % recorded on ADMITTED edges too
                ev.z_source_refined = [];
                graph = trace_graph_add_event(graph, ev);
                was_blocked = false;
            end

            relation_results(r).status = 'ok';
            relation_results(r).notes = notes;
            relation_results(r).dispatch = notes;
            relation_results(r).result = z_ref;

            % ---- trace-model coupling augmentation (verbatim from SEAMS) ----
            if ~was_blocked && isfield(notes, 'mode')
                si = find(strcmp(scenario.symbols, rel.source_symbol), 1);
                ti = find(strcmp(scenario.symbols, rel.target_symbol), 1);
                if ~isempty(si) && ~isempty(ti) && si ~= ti
                    % ---- multi-term identity: the row the equation states ----
                    % When build_relation_dispatch parsed the identity's
                    % expression as an n-ary sum, emit THAT row rather than the
                    % two-symbol one. For v1 brake CR4, `g_bridge = d_disc +
                    % w_pad`, this is
                    %     G(d_disc,:)xi + G(w_pad,:)xi - G(g_bridge,:)xi
                    %         = c(g_bridge) - c(d_disc) - c(w_pad) = 0
                    % in place of the unsatisfiable `w_pad == g_bridge` whose
                    % right-hand side was 30 against a span of 7. CR3, the
                    % d_disc slot of the same equation, is typed `parametric`
                    % and emits NO coupling row, so the full row appears exactly
                    % once and nothing is double counted.
                    sum_done = false;
                    if strcmp(notes.mode, 'identity_coupled') && ...
                            isfield(notes, 'identity_sum') && ~isempty(notes.identity_sum)
                        % IS, not S: S is the scoping rule, read by every later
                        % check_allowed. Reusing the name made every gate after
                        % the first identity_sum relation admit (OD2 F1).
                        IS = notes.identity_sum;
                        A_row = -G_tm(ti, :);
                        b_row =  c_tm(ti);
                        ok_all = true;
                        for q = 1:numel(IS.syms)
                            qi = find(strcmp(scenario.symbols, IS.syms{q}), 1);
                            if isempty(qi), ok_all = false; break; end
                            % coeffs, not signs: a term whose magnitude is not
                            % 1 would otherwise enter the row as +/-1 and
                            % contradict the transform, which uses the
                            % coefficient (build_relation_dispatch, identity).
                            A_row = A_row + IS.coeffs(q) * G_tm(qi, :);
                            b_row = b_row - IS.coeffs(q) * c_tm(qi);
                        end
                        if ok_all
                            if ~(all(abs(A_row) < 1e-15) && abs(b_row) < 1e-15)
                                A_tm = [A_tm; A_row]; b_tm = [b_tm; b_row]; %#ok<AGROW>
                            end
                            sum_done = true;
                        end
                    end

                    cpl_coeff = []; cpl_offset = [];
                    if sum_done
                        % handled above
                    elseif strcmp(notes.mode, 'affine_exact')
                        cpl_coeff = notes.alpha; cpl_offset = notes.affine_offset;
                    elseif strcmp(notes.mode, 'identity_coupled')
                        cpl_coeff = 1; cpl_offset = 0;
                    end
                    if ~isempty(cpl_coeff)
                        A_row = cpl_coeff * G_tm(si, :) - G_tm(ti, :);
                        b_row = -cpl_offset - cpl_coeff * c_tm(si) + c_tm(ti);
                        if ~(all(abs(A_row) < 1e-15) && abs(b_row) < 1e-15)
                            A_tm = [A_tm; A_row]; b_tm = [b_tm; b_row]; %#ok<AGROW>
                        end
                    end
                end
            end

            % ---- forward writeback via andSelective (mirror SEAMS line 176) ----
            % SEAMS only refines the target model when the CS strategy returns an
            % n-dimensional Z_new. For projected/branch modes (constraint_based,
            % disambiguation, guarded) its cs_func returns a 2-row view, so
            % and_selective(n-row, 2-row) throws and the try/catch leaves the
            % model UNCHANGED. We mirror that by writing back only for the
            % coupling modes; otherwise a self-intersection here would silently
            % alter the model's generator representation (breaking the
            % column-indexed tighten_all collateral downstream).
            % ---- EQUATION-GROUPED WRITEBACK ----------------------------------
            % A deferrable equation takes ONE writeback, at its last slot, from
            % the composed transform F_eq = I + sum_j coeff_j e_t e_{u_j}'.
            % Composition is exact because the slots share a source model, run
            % consecutively, and no argument is the target itself, so
            % F_2(F_1 Z + f_1) + f_2 = (I + sum coeff_j e_t e_uj') Z + f_1 + f_2.
            %
            % Intersecting after every slot -- what the per-slot path does --
            % clips a PARTIAL sum against L and lets later slots accumulate onto
            % an already-truncated set. SEMANTICS.md §3 forbids that direction.
            % Single-slot equations are left completely alone: their image is
            % whatever the dispatch mode produced, and recomputing it as a plain
            % affineImage discards mode-specific geometry (it cost the diamond
            % its tightening: x4 [20,100] instead of [48,72]). Only a genuine
            % multi-slot equation needs the composed transform.
            n_slots_r = sum(plan.group == plan.group(r));
            do_defer = plan.deferrable(r) && n_slots_r > 1 ...
                       && ~was_blocked && writes_back(notes.mode);
            if strcmp(getenv('MMSCORE_DEBUG_EQ'), '1')
                fprintf(['[EQdbg] %-6s %-8s->%-8s mode=%-22s slots=%d ' ...
                         'deferrable=%d blocked=%d writes=%d last=%d => defer=%d\n'], ...
                        rel.id, rel.source_symbol, rel.target_symbol, notes.mode, ...
                        n_slots_r, plan.deferrable(r), was_blocked, ...
                        writes_back(notes.mode), plan.is_last(r), do_defer);
            end
            if do_defer
                g = plan.group(r);
                if isempty(eq_F{g})
                    eq_F{g} = eye(size(F, 1)); eq_f{g} = zeros(size(f));
                end
                eq_F{g} = eq_F{g} + (F - eye(size(F, 1)));   % add this slot's off-diagonal
                eq_f{g} = eq_f{g} + f;
                % Linearisation remainder. taylm_remainder bounds the FULL
                % expression over the box of every involved element, not the
                % slot's own term ("the bound is over the full box of involved
                % elements; each per-source relation of a multi-source
                % expression adds the full remainder -- doubly conservative,
                % still sound"). So every slot of one equation carries the SAME
                % bound, and the composed image needs it applied ONCE. Taking
                % the max is defensive; summing would re-apply it per slot,
                % which is what the per-slot path did.
                if isfield(notes, 'remainder') && ~isempty(notes.remainder) ...
                        && ~isnan(notes.remainder)
                    if isnan(eq_rem(g)), eq_rem(g) = notes.remainder;
                    else, eq_rem(g) = max(eq_rem(g), notes.remainder); end
                end
                if ~plan.is_last(r)
                    relation_results(r).status = 'ok';
                    relation_results(r).notes = notes;
                    relation_results(r).dispatch = notes;
                    continue;                                % writeback deferred
                end
                F = eq_F{g}; f = eq_f{g};
                Z_src_ifs = to_ifs(src_model.Z, model_ids(src_model));
                Z_eq = Z_src_ifs.affineImage(F, f);   % instance method, not static
                % SOUNDNESS: the composed image is the LINEARISED map. Without
                % the remainder it under-approximates -- it excluded genuinely
                % reachable states on 16 events (v1 automotive P_useful gave
                % [68.36,78.84] against a sampled truth of [68.4,78.88]).
                ti_eq = find(strcmp(scenario.symbols, rel.target_symbol), 1);
                if ~isnan(eq_rem(g)) && eq_rem(g) > 0 && ~isempty(ti_eq)
                    Z_eq = mmscore.adapt.inflateRemainder(Z_eq, ti_eq, eq_rem(g));
                end
                z_ref = to_conzono(Z_eq);
                % CLASS (v), applied HERE so the recorded image and the operand
                % that andSelective actually intersects are the same object.
                % Applying it only to the operand made the gate hand the core a
                % WIDER D than mmscore used, which reads as a containment failure
                % even when mmscore is sound.
                own_eq = target_local_cols(scenario, src_model, rel.target_symbol);
                if ~isempty(own_eq) && ~isempty(ti_eq)
                    Gz = z_ref.G; Gz(ti_eq, own_eq) = 0;
                    z_ref = mmscore.adapt.toCZ(z_ref.c, Gz, z_ref.A, z_ref.b);
                    z_ref = to_conzono(z_ref);
                end
                if strcmp(getenv('MMSCORE_DEBUG_EQ'), '1')
                    fprintf('[EQ] %-10s target %-12s slots=%d  composed D formed\n', ...
                            rel.id, rel.target_symbol, n_slots_r);
                end
            end

            if ~was_blocked && writes_back(notes.mode)
                Z_tgt_cz  = to_ifs(tgt_model.Z, model_ids(tgt_model));
                % STAGE 2: the incoming image keeps its constraint block.
                %
                % This line used to be
                %     Z_src_noc = mmscore.adapt.toCZ(z_ref.c, z_ref.G);
                % which dropped A and b. WHY IT STRIPPED: SEAMS fidelity and
                % nothing else. SEAMS run_mms_scenario.m:167 writes
                %     Z_src_noc = conZonotope(Z_new.c, Z_new.G);
                % -- the two-argument CORA constructor -- and MMSCORE mirrored it
                % verbatim when the writeback landed (commit 831589f, "mirror
                % SEAMS line 176"). There is no comment defending it, no core
                % limitation behind it, and no test that fails when the block is
                % kept. The core's own intersect keeps BOTH operands' blocks
                % (CZ.m:133, A3 = [A1p; A2p; G1p - G2p]).
                %
                % WHAT IT COST: across both corpora the operand arrived with ZERO
                % constraint rows on all 444 writeback events, discarding 4084
                % rows in total. Those rows are what make the image tight, so the
                % writeback was intersecting against a box hull instead of the
                % image. On the reconvergent diamond it is why x4 came out as its
                % bare native band [20,100] rather than [48,72]: the row
                % 20*xi_a = 4*xi_b that had restricted x2 to [16,24] was thrown
                % away before the coupling saw it.
                G_D = z_ref.G;
                if false   % class (v) is now applied to z_ref itself, above
                    % ---- CLASS (v): D must carry only what the ARGUMENTS deliver.
                    % F = I + sum coeff_j e_t e_uj' keeps the (t,t) diagonal, so on
                    % an intra-model equation the target row of F*G_src also
                    % contains the TARGET's own generator columns -- its native
                    % band, or the retained result of an EARLIER, DIFFERENT
                    % equation. Neither is delivered by this equation's
                    % arguments, and leaving them in makes B = L n extent(D)
                    % collapse to L (190 of 222 partial slots did exactly that).
                    %
                    % Safe only because the slots are contiguous and no writeback
                    % happened inside this equation, so the block cannot hold a
                    % partial slot of the equation now being written.
                    own = target_local_cols(scenario, src_model, rel.target_symbol);
                    if ~isempty(own)
                        ti_row = find(strcmp(scenario.symbols, rel.target_symbol), 1);
                        if ~isempty(ti_row), G_D(ti_row, own) = 0; end
                    end
                end
                Z_src = mmscore.adapt.toCZ(z_ref.c, G_D, z_ref.A, z_ref.b);
                [Z_safe, wb_st] = mmscore.adapt.andSelective(Z_tgt_cz, Z_src, declared_dims);
                relation_results(r).writeback_status = wb_st;   % OD2b C3: 'ok' | 'empty' | 'solver_failed'
                models(rel.target_model_index).Z = cora(Z_safe);
                % carry the result's factor ids alongside the stored set, so
                % the next relation that reads this model sees the same
                % identities rather than freshly minted ones
                models(rel.target_model_index).gen_ids = safe_ids(Z_safe);
                if ~isfield(graph, 'writeback'), graph.writeback = struct(); end
                wb_key = safe_field(rel.target_symbol, 'm_');
                graph.writeback.(wb_key).step = step + 0.5;
                graph.writeback.(wb_key).Z_refined = struct('c', Z_safe.c, 'G', Z_safe.G);
                graph.writeback.(wb_key).model_idx = rel.target_model_index;
                graph.writeback.(wb_key).model_name = rel.target_symbol;
                wb_key_rec = wb_key;

                % ---- matched pair at this writeback event (opt-in) ----
                % D_operand is what the restriction is actually applied to;
                % D_incoming is the same image BEFORE its constraint block is
                % stripped at :260. The stripping is an operation involved in
                % producing B_e, so both are recorded and neither is assumed to
                % stand for the other.
                if record_wb_pairs
                    wb_pairs{end+1} = struct( ...
                        'step',          step, ...
                        'relation_id',   rel.id, ...
                        'source_symbol', rel.source_symbol, ...
                        'target_symbol', rel.target_symbol, ...
                        'upr_type',      rel.upr_type, ...
                        'mode',          notes.mode, ...
                        'n_slots',       n_slots_r, ...
                        'composed',      do_defer, ...
                        'eq_group',      plan.group(r), ...
                        'eq_is_last',    plan.is_last(r), ...
                        'declared_dims', declared_dims(:)', ...
                        'target_dim',    find(strcmp(scenario.symbols, rel.target_symbol), 1), ...
                        'source_dim',    find(strcmp(scenario.symbols, rel.source_symbol), 1), ...
                        'L',          pack_cz(Z_tgt_cz), ...    % local admissible set
                        'D_operand',  pack_cz(Z_src), ...       % incoming image, as intersected
                        'D_incoming', pack_cz(to_ifs(z_ref)), ...% incoming image, constraints intact
                        'B',          pack_cz(Z_safe)); %#ok<AGROW>
                end
            end

            % ---- record this relation's delta for later incremental reuse ----
            if record_history
                ti = rel.target_model_index;
                h = struct('blocked', was_blocked, 'ev', ev, 'notes', notes, ...
                    'tgt_idx', ti, 'tgt_Z_after', models(ti).Z, ...
                    'A_add', A_tm(A_before+1:end, :), 'b_add', b_tm(A_before+1:end, :), ...
                    'attr_tgt', attr_tgt, 'attr_val', attr_val, 'wb_key', wb_key_rec, 'wb', [], ...
                    'writeback_status', relation_results(r).writeback_status, ...
                    'cs_status', relation_results(r).cs_status);
                if ~isempty(wb_key_rec), h.wb = graph.writeback.(wb_key_rec); end
                hist{step} = h;
            end
        catch ME
            relation_results(r).status = 'error';
            relation_results(r).error = ME.message;
            if getf(options,'stop_on_error',false), rethrow(ME); end
        end
    end

    % ---- RUN-LEVEL GUARD: a relation error must not pass silently -----------
    % Every relation body runs inside a try/catch that records the failure on
    % relation_results and carries on. That is how a broken equation path stayed
    % invisible while the run reported success and the suites stayed green. An
    % evaluation run now FAILS on any relation error and names them. Set
    % options.allow_relation_errors = true to override; the override is recorded
    % on the results so no output can claim a clean run without saying so.
    err_ids = {}; err_msgs = {};
    for q = 1:numel(relation_results)
        if strcmp(relation_results(q).status, 'error')
            err_ids{end+1} = relation_results(q).id; %#ok<AGROW>
            m = '';
            if isfield(relation_results(q), 'error'), m = relation_results(q).error; end
            err_msgs{end+1} = sprintf('%s: %s', relation_results(q).id, m); %#ok<AGROW>
        end
    end
    allow_rel_err = getf(options, 'allow_relation_errors', false);
    results_relation_errors = struct('n', numel(err_ids), 'ids', {err_ids}, ...
                                     'messages', {err_msgs}, 'allowed', allow_rel_err);
    if ~isempty(err_ids) && ~allow_rel_err
        error('mmscore:runScenario:RelationError', ...
            ['%d relation(s) failed and were silently skipped: %s\n' ...
             'Set options.allow_relation_errors = true to proceed anyway; the ' ...
             'override is then recorded on results.relation_errors.allowed.'], ...
            numel(err_ids), strjoin(err_msgs, ' | '));
    end

    if size(A_tm, 1) > 0
        trace_models(1).Z = conZonotope(c_tm, G_tm, A_tm, b_tm);
    end

    results = struct();
    results.scenario = scenario;
    results.trace_model = trace_models;
    results.models = models;
    results.graph = graph;
    results.relations = relation_results;
    results.forward_query = struct('source', forward_symbol, 'targets', {query_forward(graph, forward_symbol)});
    [bs, bp] = query_backward(graph, query_symbol);
    results.backward_query = struct('target', query_symbol, 'sources', {bs}, 'paths', {bp});
    results.blocked_query = struct('events', {query_blocked(graph)});
    if record_history, results.history = hist; end
    if record_wb_pairs
        results.writeback_pairs = wb_pairs;
        results.symbols = scenario.symbols;
    end
    results.incremental = struct('n_reused', n_reused, 'n_recomputed', n_recomp, 'n_relations', nrel);
    % Recorded on every run, so downstream output can state whether relation
    % errors occurred and whether they were deliberately allowed.
    results.relation_errors = results_relation_errors;
    results.guarantee = guarantee_labels(scenario, relation_results);   % OD2 F13
    results.writeback_mode = ternary_str(per_slot, 'per_slot', 'per_equation');
    results.summary = struct('num_nodes', numel(graph.nodes), 'num_edges', numel(graph.edges), ...
        'blocked_edges', numel(query_blocked(graph)), ...
        'ok_relations', sum(strcmp({relation_results.status}, 'ok')), ...
        'failed_relations', sum(strcmp({relation_results.status}, 'error')));
    if isfield(graph, 'writeback')
        results.summary.writeback_nodes = numel(fieldnames(graph.writeback));
    else
        results.summary.writeback_nodes = 0;
    end
end

function P = scenario_id_pairs(scenario)
%SCENARIO_ID_PAIRS  {element id, symbol} over every element of the scenario
%   (all models), for resolve_element_ids. Empty if the scenario carries no index.
    P = cell(0, 2);
    if ~isfield(scenario, 'element_index_by_id') || ~isa(scenario.element_index_by_id, 'containers.Map')
        return;
    end
    k = keys(scenario.element_index_by_id); v = values(scenario.element_index_by_id);
    P = [k(:), cellfun(@(e) e.symbol, v(:), 'UniformOutput', false)];
end

function G = guarantee_labels(scenario, relation_results)
%GUARANTEE_LABELS  OD2 F13. A physical relation whose linearisation remainder
%   is NaN (not determined, e.g. unresolved_params) is propagated with no
%   inflation, i.e. as if the remainder were 0. Its target, and everything
%   downstream of it over physical relations, is labelled NOT_GUARANTEED.
%   Numbers are unchanged; the label is what used to be lost.
    syms = scenario.symbols(:)';
    ng = false(size(syms));
    phys = false(1, numel(scenario.relations));
    for r = 1:numel(scenario.relations)
        rel = scenario.relations(r);
        phys(r) = ~strcmp(rel.upr_type, 'constraint_based');
        if ~phys(r) || r > numel(relation_results), continue; end
        n = relation_results(r).notes;
        if isstruct(n) && isfield(n, 'remainder') && ~isempty(n.remainder) && isnan(n.remainder)
            ng = ng | strcmp(syms, rel.target_symbol);
        end
    end
    changed = true;
    while changed
        changed = false;
        for r = 1:numel(scenario.relations)   % v21 label post-pass: carried across constraint edges too, so parts are labelled
            rel = scenario.relations(r);
            if any(ng(strcmp(syms, rel.source_symbol))) && ~any(ng(strcmp(syms, rel.target_symbol)))
                ng = ng | strcmp(syms, rel.target_symbol); changed = true;
            end
        end
    end
    G = struct('not_guaranteed', {syms(ng)}, 'undecided', {undecided_closure(scenario, relation_results, syms, phys)}, ...
               'nonlinear_upstream', {nonlinear_closure(scenario, relation_results, syms, phys)});
end

function u = nonlinear_closure(scenario, relation_results, syms, phys)
%NONLINEAR_CLOSURE  OD2b B6. r_e is built from root generators times path
%   transforms and does NOT include linearisation remainders (the reserved
%   block lambda of SEMANTICS' 2026-09-30 amendment is not implemented in
%   MMSCORE). Every target of a relation with a remainder r > 0, or with a
%   non-affine operator and no bound, and everything downstream of it, is
%   therefore labelled: its r_e is not guaranteed, and its paper numbers come
%   from phase2-design's module (user decision, option 1).
    nl = false(size(syms));
    for r = 1:min(numel(scenario.relations), numel(relation_results))
        if ~phys(r), continue; end
        rel = scenario.relations(r); n = relation_results(r).notes;
        rem = NaN; if isstruct(n) && isfield(n, 'remainder') && ~isempty(n.remainder), rem = n.remainder; end
        op = ''; if isfield(rel, 'operator'), op = lower(strtrim(rel.operator)); end
        nonaffine_op = ~strcmp(op, 'affine');
        if (~isnan(rem) && rem > 0) || (isnan(rem) && nonaffine_op && isstruct(n) && isfield(n, 'remainder'))
            nl = nl | strcmp(syms, rel.target_symbol);
        end
    end
    changed = any(nl);
    while changed
        changed = false;
        for r = 1:numel(scenario.relations)   % v21 label post-pass: carried across constraint edges too, so parts are labelled
            rel = scenario.relations(r);
            if any(nl(strcmp(syms, rel.source_symbol))) && ~any(nl(strcmp(syms, rel.target_symbol)))
                nl = nl | strcmp(syms, rel.target_symbol); changed = true;
            end
        end
    end
    u = syms(nl);
end

function s = zref_status_of(zst)
%ZREF_STATUS_OF  compute_znew's status -> the edge's z_ref label (OD2b B3).
    switch zst
        case 'empty',                        s = 'empty';
        case {'solver_failed', 'and_failed'}, s = 'undecided';
        otherwise,                           s = 'ok';
    end
end

function u = undecided_closure(scenario, relation_results, syms, phys)
%UNDECIDED_CLOSURE  OD2b C3/C6 (eval_fix/od2b/PREREG.md §1.1). The target of
%   every relation whose writeback the solver could not decide
%   (writeback_status 'solver_failed') or whose cs_func could not decide an
%   intersection (cs_status 'solver_failed' | 'and_failed'), and everything
%   downstream of it over physical relations. At these elements an 'empty' /
%   'infeasible' status is reported as 'solver_failed' (undecided_relabel).
    un = false(size(syms));
    for r = 1:min(numel(scenario.relations), numel(relation_results))
        rr = relation_results(r);
        if any(strcmp(rr.writeback_status, {'solver_failed'})) ...
                || any(strcmp(rr.cs_status, {'solver_failed', 'and_failed'}))
            un = un | strcmp(syms, scenario.relations(r).target_symbol);
        end
    end
    changed = any(un);
    while changed
        changed = false;
        for r = find(phys)
            rel = scenario.relations(r);
            if any(un(strcmp(syms, rel.source_symbol))) && ~any(un(strcmp(syms, rel.target_symbol)))
                un = un | strcmp(syms, rel.target_symbol); changed = true;
            end
        end
    end
    u = syms(un);
end

% ---------- Z_new by dispatch mode (iFS geometry) ----------
function [Z, st] = compute_znew(notes, cs_func, Zsrc, Ztgt, F, f, declared_dims, tgt_idx, src_ids, tgt_ids)
    % st (OD2b C3/C6): '' for a plain affine image; andSelective's status for
    % the bidirectional swap; 'and_failed' when a cs_func could not decide an
    % intersection (cs_status_note), else 'ok'.
    st = '';
    if nargin < 9, src_ids = []; end
    if nargin < 10, tgt_ids = []; end
    switch notes.mode
        case {'parametric_coupled','affine_exact','identity_coupled','identity_direct', ...
              'structural_coupled','structural_same_dim','fallback_identity','identity_placeholder'}
            Z = affineImage(to_ifs(Zsrc, src_ids), F, f);            % pure affine image, ids carried
        case 'identity_bidir_bidirectional'
            % bidirectional identity swap -> target refined by (identity-mapped)
            % source. andSelective (NOT native intersect) on the declared pair.
            Zs = mmscore.adapt.toCZ(Zsrc.c, Zsrc.G, [], [], src_ids);  % identity image, stripped
            [Z, st] = mmscore.adapt.andSelective(to_ifs(Ztgt, tgt_ids), Zs, declared_dims);
        otherwise
            % constraint_based / disambiguation / guarded: NOT freedom-bearing
            % (the target is a native_gens==0 spec bound, never scored for
            % freedom). But certified_extent_lp (RQ4) reads this z_ref to measure
            % the bounded quantity behind the certified part, which requires the
            % projected-view / halfspace-split geometry (constraintBased_cs), not
            % an affine image. Reproduce it faithfully via the dispatch's cs_func
            % (CORA-backed, same substrate as the iFS core). Writeback stays
            % skipped (writes_back == false), mirroring SEAMS whose projected-view
            % cs_func writeback throws on the dimension mismatch.
            cs_status_note('reset');
            Z = cs_func(Zsrc, Ztgt, F, f);
            Z = cz_normalize_cora(Z);   % OD2b B4 (user point 3): A is rows x size(G,2)
            st = cs_status_note('get');
            if isempty(st)
                % OD2b B3: the label is decided on the RETURNED set, by the
                % three-valued LP (exact Farkas certificate for 'empty'), so
                % it does not depend on which internal site made a marker or
                % on whether CORA's reduce rewrote it afterwards.
                st = 'ok';
                try
                    fs = cz_feasibility(Z.A, Z.b);
                    if strcmp(fs, 'infeasible'), st = 'empty';
                    elseif strcmp(fs, 'undecided'), st = 'and_failed'; end
                catch
                    st = 'and_failed';
                end
            end
    end
    % ---- conservative-linearization remainder (REAL semantics) ----
    if ~isa(Z, 'mms.rep.CZ'), return; end   % cs_func edges carry no remainder
    % Mirrors SEAMS apply_conservative_remainder + inflate_dim: for a
    % non-affine relation linearized at the nominal, Z_new is Minkowski-inflated
    % by ONE generator r*e_tgt (r = the Taylor-model bound). r == 0 for exact
    % affine relations (no column added); r > 0 for genuinely non-affine ones
    % (e.g. automotive's parametric edges carry r = 0.15). This is what makes
    % the enclosure sound; omitting it under-approximates.
    if isfield(notes, 'remainder') && ~isempty(tgt_idx)
        Z = mmscore.adapt.inflateRemainder(Z, tgt_idx, notes.remainder);
    end
end

function s = pack_cz(Z)
%PACK_CZ  Plain-struct snapshot of a set, constraint block INCLUDED.
%   graph.writeback stores c and G only. A half-width read from c/G alone is
%   the unconstrained interval hull, which for an andSelective result is the
%   LOCAL set's hull -- the coupling rows that make it an intersection live
%   entirely in A and b. Dropping them would silently report L_e where B_e was
%   asked for. Nothing is copied by reference; these are the values as of this
%   step, not a handle onto a model that later steps mutate.
    A = []; b = [];
    try, A = Z.A; catch, end
    try, b = Z.b; catch, end
    cz_assert_rows(A, 'src/+mmscore/+prop/runScenario.m:774');   % OD2b B4: unreached on v2, unfixed by design; loud if an m x 0 block arrives
    if isempty(A), A = zeros(0, size(Z.G, 2)); b = zeros(0, 1); end
    s = struct('c', Z.c, 'G', Z.G, 'A', A, 'b', b);
end

function tf = writes_back(mode)
    % Modes whose Z_new is n-dimensional (SEAMS writeback succeeds). Projected/
    % branch modes (constraint_based/disambiguation/guarded) are excluded — their
    % SEAMS writeback throws on the dimension mismatch and leaves the model as-is.
    tf = ismember(mode, {'parametric_coupled','affine_exact','identity_coupled', ...
        'identity_direct','structural_coupled','structural_same_dim', ...
        'identity_bidir_bidirectional','fallback_identity','identity_placeholder'});
end

function ids = model_ids(m)
%MODEL_IDS  The model's factor ids, or empty when it carries none.
    ids = [];
    if isstruct(m) && isfield(m, 'gen_ids'), ids = m.gen_ids(:)'; end
    try
        if numel(ids) ~= size(m.Z.G, 2), ids = []; end
    catch
        ids = [];
    end
end

function ids = safe_ids(Z)
    ids = [];
    try, ids = Z.ids(:)'; catch, end
end

function cz = to_ifs(Z, ids)
%TO_IFS  conZonotope -> mms.rep.CZ, CARRYING the caller's factor ids.
%   Called without ids only for a throwaway set whose columns are genuinely
%   new. On the model write path the ids must be passed, or the conversion
%   re-mints and factor sharing across models is silently lost.
    A = []; b = [];
    try, A = Z.A; catch, end
    try, b = Z.b; catch, end
    if nargin < 2, ids = []; end
    cz = mmscore.adapt.toCZ(Z.c, Z.G, A, b, ids);
end

function Zc = to_conzono(Z)
    if isa(Z, 'conZonotope'), Zc = Z; return; end
    if isa(Z, 'mms.rep.CZ'), Zc = cora(Z); return; end
    A = []; b = []; try, A = Z.A; b = Z.b; catch, end
    cz_assert_rows(A, 'src/+mmscore/+prop/runScenario.m:819');   % OD2b B4: unreached on v2, unfixed by design; loud if an m x 0 block arrives
    if isempty(A), Zc = conZonotope(Z.c, Z.G); else, Zc = conZonotope(Z.c, Z.G, A, b); end
end

function q = target_row_in(G_row, symbol, symbols, projected_row)
%TARGET_ROW_IN  Index of SYMBOL's row within the transformed block.
%   Same rule certified_extent_lp.m:20-25 uses to find the bounded quantity:
%   a global set is indexed by the symbol's global row; a projected view is
%   ordered [source, target], so the target is row 2 and the source row 1.
%   PROJECTED_ROW selects which of those to return in the projected case
%   (default 2, the target). Returns [] when neither applies, which leaves
%   scope_magnitude's exact reading as NaN rather than guessing a row.
    if nargin < 4, projected_row = 2; end
    q = [];
    if isempty(G_row), return; end
    nr = size(G_row, 1);
    if nr == numel(symbols)
        q = find(strcmp(symbols, symbol), 1);
    elseif nr >= 2
        q = projected_row;
    elseif nr == 1
        q = 1;
    end
end


function d = declared_pair(rel, symbols)
    d = [];
    for sc = {rel.source_symbol, rel.target_symbol}
        idx = find(strcmp(symbols, sc{1}));
        if ~isempty(idx), d = union(d, idx); end
    end
end

function form = rule_form_of(forms, rel)
%RULE_FORM_OF  The validated form of a rule edge; an unvalidated rule is an error.
    k = find(strcmp({forms.relation}, rel.id), 1);
    if isempty(k)
        error('mmscore:rules:unvalidated', ...
              'rule edge %s (%s -> %s) was not validated by validate_rule_forms', ...
              rel.id, rel.source_symbol, rel.target_symbol);
    end
    form = forms(k).form;
end

function k = safe_field(name, prefix)
    k = regexprep(name, '[^a-zA-Z0-9_]', '_');
    if ~isempty(k) && ~isletter(k(1)), k = [prefix k]; end
end

function v = getf(o, name, def)
    if isfield(o, name), v = o.(name); else, v = def; end
end

function opts = default_model_opts(opts)
    if ~isfield(opts,'reduce'), opts.reduce = false; end
    if ~isfield(opts,'reduceMethod'), opts.reduceMethod = 'girard'; end
    if ~isfield(opts,'reduceOrder'), opts.reduceOrder = 200; end
    if ~isfield(opts,'verbose'), opts.verbose = false; end
end

function cols = target_local_cols(scenario, src_model, target_symbol)
%TARGET_LOCAL_COLS  The target element's own generator columns INSIDE this
%   model's local layout, or [] when the model does not carry that element.
%
%   Models are stacked in uses_idx order (model_aggregation -> stack_independent_cPZ),
%   each element contributing col_ranges{i} columns, so an element's local offset
%   is the sum of the widths declared before it. Slack columns appended by a
%   later andSelective sit at the END and are zero in G, so they need no
%   special handling here.
    cols = [];
    ti = find(strcmp(scenario.symbols, target_symbol), 1);
    if isempty(ti), return; end
    off = 0;
    for q = src_model.uses_idx
        cr = scenario.col_ranges{q};
        w = 0;
        if cr(2) >= cr(1), w = cr(2) - cr(1) + 1; end
        if q == ti
            if w > 0, cols = off + (1:w); end
            return;
        end
        off = off + w;
    end
end

function s = ternary_str(c, a, b)
    if c, s = a; else, s = b; end
end
