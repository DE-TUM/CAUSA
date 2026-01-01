function [cs_func, F, f, notes] = build_relation_dispatch(rel, Z_source, Z_target, scenario_symbols, global_widths, id_pairs)
% BUILD_RELATION_DISPATCH  Map an MMS relation to a CS adapter and affine map.
%
% This helper is shared by run_mms_scenario and the scoping consistency
% checker so pre-flight checks use the same conservative relation semantics
% as runtime propagation.

    if nargin < 5
        global_widths = zeros(numel(scenario_symbols), 1);
    end
    if nargin < 6
        id_pairs = {};   % element id -> symbol, for the remainder code (v21 label post-pass)
    end

    n = size(Z_source.c, 1);
    F = eye(n);
    f = zeros(n, 1);
    notes = struct();
    notes.mode = 'identity_placeholder';
    notes.detail = '';

    % Resolve source and target dimension indices in the global state space.
    src_idx = find(strcmp(scenario_symbols, rel.source_symbol), 1);
    tgt_idx = find(strcmp(scenario_symbols, rel.target_symbol), 1);
    cross_dim = ~isempty(src_idx) && ~isempty(tgt_idx) && src_idx ~= tgt_idx;

    switch lower(rel.upr_type)
        case 'parametric'
            % DIAGNOSTIC (2026-09-14): prefer a DECLARED affine_coeff over the
            % expression-derived Jacobian.
            %
            % compute_coupling_alpha resolves the coupling by parsing the
            % relation's expression against scenario_symbols. The rebuilt corpus
            % writes expressions in ELEMENT-ID space ("e77 = 53193.1*e76 + ...")
            % rather than symbol space ("P_useful = eta_motor * P_motor"), so the
            % parse fails and it returns its documented unity fallback
            % (since removed, 2026-09-30: an underivable coefficient is now
            % undefined, see coupling_coefficient below) with is_nominal = true — a
            % value its own header says "must not be read as physics" (:21).
            % Result before this change: all 346 parametric edges across the ten
            % rebuilt domains propagated with alpha = 1, i.e. identity transfer,
            % while the corpus's populated affine_coeff values were never read
            % (only case 'affine' consulted them).
            %
            % CORRECTED 2026-09-30. This comment used to say the guard is inert
            % on the committed corpus because affine_coeff is null on every
            % relation there. That is false: on the v2 corpus
            % (mmscore.io.corpus(), 11 domains), all 346 relations with
            % upr_type parametric and operator affine carry a finite scalar
            % affine_coeff, so this guard fires on every one of them, and alpha
            % is the declared coefficient, never the Jacobian. Their expressions
            % are written in element-id space, so the parser cannot resolve
            % them anyway (eval_fix/UNKNOWN_NAME_CENSUS.md). The 10 structural
            % relations in the 'structural' case below do not consult
            % affine_coeff.
            require_nonaffine_module(rel);
            [alpha, alpha_info] = coupling_coefficient( ...
                rel, Z_source, scenario_symbols, src_idx, tgt_idx);
            if cross_dim
                F(tgt_idx, src_idx) = alpha;
                f(tgt_idx) = -alpha * Z_source.c(src_idx);
            end
            notes.mode = 'parametric_coupled';
            notes.alpha = alpha;
            notes.alpha_source = alpha_info.method;
            notes.alpha_unresolved = alpha_info.unresolved;
            notes.alpha_is_nominal = alpha_info.is_nominal;
            notes.detail = sprintf('F(%d,%d)=%.4g', tgt_idx, src_idx, alpha);
            if alpha_info.is_nominal
                notes.detail = sprintf('%s [NOMINAL: %s]', notes.detail, ...
                    describe_nominal_alpha(alpha_info));
            end
            [cs_func, notes] = apply_conservative_remainder( ...
                rel, scenario_symbols, Z_source.c, global_widths, ...
                tgt_idx, cross_dim, alpha_info.is_nominal, notes, id_pairs);
        case 'affine'
            [coeff, offset] = affine_params( ...
                rel, Z_source.c, scenario_symbols, src_idx);
            if cross_dim
                F(tgt_idx, src_idx) = coeff;
                f(tgt_idx) = offset - coeff * Z_source.c(src_idx);
            end
            cs_func = @parametric_cs_adapted;
            notes.mode = 'affine_exact';
            notes.alpha = coeff;
            notes.affine_offset = offset;
            notes.alpha_source = 'declared_constant';
            notes.alpha_is_nominal = false;
            notes.remainder = 0;
            notes.soundness = 'exact_affine';
            notes.detail = sprintf( ...
                'F(%d,%d)=%.6g offset=%.6g (exact affine)', ...
                tgt_idx, src_idx, coeff, offset);
        case 'identity'
            % The expression is parsed BEFORE the transform is set, because the
            % coefficient this relation's source carries in the equation is what
            % the transform must use. Previously F was pinned to 1.0 for every
            % argument slot and the parsed coefficients reached only the
            % trace-model constraint row, so `z = x - y` propagated as
            % `z = x + y`: the forward compound map that r_e is read from never
            % saw the sign. A slot whose expression does not parse keeps 1.0,
            % which is the historical behaviour for exactly those relations.
            identity_sum = parse_sum_expression(rel, scenario_symbols);
            slot_coeff = 1.0;
            if ~isempty(identity_sum)
                hit = strcmp(identity_sum.syms, rel.source_symbol);
                if any(hit)
                    % summed, so a symbol appearing in several slots of the
                    % same equation contributes each of them
                    slot_coeff = sum(identity_sum.coeffs(hit));
                end
            end
            if cross_dim
                F(tgt_idx, src_idx) = slot_coeff;
                f(tgt_idx) = -slot_coeff * Z_source.c(src_idx);
                cs_func = @parametric_cs_adapted;
                notes.mode = 'identity_coupled';
                notes.detail = sprintf( ...
                    'F(%d,%d)=%.6g (cross-dim)', tgt_idx, src_idx, slot_coeff);
            else
                cs_func = @identity_cs_adapted;
                notes.mode = 'identity_direct';
            end
            notes.slot_coeff = slot_coeff;
            notes.identity = infer_identity_info(rel);
            notes.identity.effective_transform = notes.mode;
            notes.identity.effective_F = F;
            notes.identity.effective_f = f;
            % ---- multi-term identity: carry the FULL expression ----
            % An `identity` relation whose expression is an n-ary equation is
            % one ARGUMENT SLOT of that equation, not an assertion that the two
            % symbols are equal. v1 brake_caliper CR4 is the case: its
            % expression is `g_bridge = d_disc + w_pad` and its upr_sigma is
            % `sigma(w_pad) = g_bridge - d_disc`, both recording the three-term
            % sum, while only upr_type says `identity`. The trace-model coupling
            % in runScenario reads that type and emits a TWO-symbol row with
            % offset 0, i.e. `w_pad == g_bridge` as values, whose right-hand side
            % is 50 - 20 = 30 against an attainable span of 7 -- the empty
            % feasible set behind brake_caliper/c_max.
            %
            % identity_sum, when the expression parses as
            % `target = +/- s1 +/- s2 ...` over known symbols, lets runScenario
            % build the row the equation actually states. It is [] otherwise,
            % and every other identity relation keeps the two-symbol row
            % bit-identical. The two prose relations (automotive CR11,
            % robot_welding CR7) have no `=` and therefore do not parse -- their
            % treatment is deliberately left unchanged and undecided.
            notes.identity_sum = identity_sum;
        case 'guarded'
            cs_func = @conditional_cs_adapted;
            notes.mode = 'guarded_branch_selection';
            notes.guarded = infer_guarded_info(rel);
            notes.guarded.effective_transform = 'conditional_branch_metadata_only';
        case 'identity_bidir'
            cs_func = @bidirectional_cs_adapted;
            notes.mode = 'identity_bidir_bidirectional';
            notes.identity_bidir = infer_identity_bidir_info(rel);
            notes.identity_bidir.effective_transform = 'identity_swap_metadata_only';
            notes.identity_bidir.effective_F = eye(n);
            notes.identity_bidir.effective_f = zeros(n, 1);
        case 'structural'
            if cross_dim
                require_nonaffine_module(rel);
                % Reads the declared affine_coeff exactly as 'parametric' does
                % (2026-09-30). Before, this branch always derived alpha from
                % the expression, which in id space fell to the unit fallback:
                % all 10 structural v2 relations propagated with 1.0 instead of
                % their full-precision coefficients (eval_fix/STRUCTURAL_COEFFS.md).
                [alpha, alpha_info] = coupling_coefficient( ...
                    rel, Z_source, scenario_symbols, src_idx, tgt_idx);
                F(tgt_idx, src_idx) = alpha;
                f(tgt_idx) = -alpha * Z_source.c(src_idx);
                notes.mode = 'structural_coupled';
                notes.alpha = alpha;
                notes.alpha_source = alpha_info.method;
                notes.alpha_unresolved = alpha_info.unresolved;
                notes.alpha_is_nominal = alpha_info.is_nominal;
                if alpha_info.is_nominal
                    notes.detail = sprintf('F(%d,%d)=%.4g [NOMINAL: %s]', ...
                        tgt_idx, src_idx, alpha, describe_nominal_alpha(alpha_info));
                end
                [cs_func, notes] = apply_conservative_remainder( ...
                    rel, scenario_symbols, Z_source.c, global_widths, ...
                    tgt_idx, cross_dim, alpha_info.is_nominal, notes, id_pairs);
            else
                cs_func = @identity_cs_adapted;
                notes.mode = 'structural_same_dim';
            end
            notes.structural = infer_structural_info(rel);
            notes.structural.effective_transform = notes.mode;
            notes.structural.effective_F = F;
            notes.structural.effective_f = f;
        case 'constraint_based'
            % Each rule edge is split at ITS OWN declared bound, in ITS OWN
            % direction (2026-09-30). Before, a rule without "threshold=<num>"
            % in its note -- 74 of 75 -- fell back to the centre of global
            % symbol #1, and '>=' was split as '<=' (SUBSTITUTE_AUDIT.md A2, A3).
            constraint_info = infer_constraint_info(rel);
            [d_max, constraint_info] = declared_rule_bound( ...
                rel, Z_target, tgt_idx, global_widths, constraint_info);
            direction = rule_direction(rel);
            relation_symbols = {rel.source_symbol, rel.target_symbol};
            Z_source_rel = project_relation_view(Z_source, scenario_symbols, relation_symbols);
            Z_target_rel = project_relation_view(Z_target, scenario_symbols, relation_symbols);
            n_rel = size(Z_source_rel.c, 1);
            cs_func = @(~, ~, ~, ~) constraint_based_cs_adapted( ...
                Z_source_rel, Z_target_rel, d_max, eye(n_rel), direction);
            notes.mode = 'constraint_based_placeholder';
            notes.d_max = d_max;
            notes.direction = direction;
            notes.projected_symbols = relation_symbols;
            notes.constraint = constraint_info;
            notes.constraint.effective_transform = 'identity_safe_branch';
            notes.constraint.effective_F = eye(n_rel);
            notes.constraint.effective_f = zeros(n_rel, 1);
        case 'disambiguation'
            disamb_info = infer_disambiguation_info(rel);
            Z_source_rel = project_symbol_view(Z_source, scenario_symbols, rel.source_symbol);
            Z_target_rel = project_symbol_view(Z_target, scenario_symbols, rel.target_symbol);
            source_center = Z_source_rel.c(1);
            if disamb_info.candidate_count >= 1
                [~, selected_idx] = min(abs(disamb_info.candidate_values - source_center));
            else
                selected_idx = 1;
                disamb_info.candidate_labels = {rel.target_symbol};
                disamb_info.candidate_values = Z_target_rel.c(1);
                disamb_info.candidate_count = 1;
            end
            selected_value = disamb_info.candidate_values(selected_idx);
            F_sel = eye(1);
            f_sel = selected_value - source_center;
            cs_func = @(~, ~, ~, ~) affine_branch_selection(Z_source_rel, Z_target_rel, F_sel, f_sel);
            notes.mode = 'disambiguation_branch_selection';
            notes.projected_symbols = {rel.source_symbol, rel.target_symbol};
            notes.disambiguation = disamb_info;
            notes.disambiguation.selected_candidate_index = selected_idx;
            notes.disambiguation.selected_candidate_label = disamb_info.candidate_labels{selected_idx};
            notes.disambiguation.selected_candidate_value = selected_value;
            notes.disambiguation.effective_F = F_sel;
            notes.disambiguation.effective_f = f_sel;
        otherwise
            cs_func = @identity_cs_adapted;
            notes.mode = 'fallback_identity';
            notes.detail = sprintf('Unsupported upr_type "%s" routed through identity.', rel.upr_type);
    end
end

function structural_info = infer_structural_info(rel)
    structural_info = struct( ...
        'lhs', '', ...
        'rhs', '', ...
        'source_terms', {{}}, ...
        'term_count', 0, ...
        'composition_kind', 'unknown', ...
        'raw_expression', '', ...
        'raw_note', '', ...
        'raw_method', '');

    if isfield(rel, 'expression')
        structural_info.raw_expression = rel.expression;
        parts = regexp(rel.expression, '^\s*([^=]+)\s*=\s*(.+)$', 'tokens', 'once');
        if ~isempty(parts)
            structural_info.lhs = strtrim(parts{1});
            structural_info.rhs = strtrim(parts{2});
            if contains(structural_info.rhs, '+')
                structural_info.composition_kind = 'additive';
                source_terms = regexp(structural_info.rhs, '\+', 'split');
                cleaned_terms = {};
                for i = 1:numel(source_terms)
                    term = strtrim(source_terms{i});
                    if ~isempty(term)
                        cleaned_terms{end+1} = term; %#ok<AGROW>
                    end
                end
                structural_info.source_terms = cleaned_terms;
                structural_info.term_count = numel(cleaned_terms);
            else
                structural_info.composition_kind = 'formula';
                structural_info.source_terms = {structural_info.rhs};
                structural_info.term_count = 1;
            end
        end
    end

    if isfield(rel, 'consistency_check_result') && isstruct(rel.consistency_check_result)
        cc = rel.consistency_check_result;
        if isfield(cc, 'note')
            structural_info.raw_note = cc.note;
        end
        if isfield(cc, 'method')
            structural_info.raw_method = cc.method;
        end
    end
end

function guarded_info = infer_guarded_info(rel)
    guarded_info = struct( ...
        'guard_symbol', '', ...
        'guard_value', [], ...
        'active_branch', '', ...
        'inactive_branch', '', ...
        'raw_expression', '', ...
        'raw_sigma', '', ...
        'raw_note', '', ...
        'raw_method', '');

    if isfield(rel, 'expression')
        guarded_info.raw_expression = rel.expression;
        tok = regexp(rel.expression, '^\s*([A-Za-z0-9_]+)\s*=\s*([-+]?\d*\.?\d+)\s*=>\s*(.+?)\s*=\s*(.+)$', 'tokens', 'once');
        if ~isempty(tok)
            guarded_info.guard_symbol = strtrim(tok{1});
            guarded_info.guard_value = str2double(tok{2});
        end
    end
    if isfield(rel, 'upr_sigma')
        guarded_info.raw_sigma = rel.upr_sigma;
        tok = regexp(rel.upr_sigma, '^\s*.*?\(\s*([A-Za-z0-9_]+)\s*\)\s*=\s*([A-Za-z0-9_]+)\s*if\s*([A-Za-z0-9_]+)\s*=\s*([-+]?\d*\.?\d+),\s*else\s*([A-Za-z0-9_]+)', 'tokens', 'once');
        if ~isempty(tok)
            guarded_info.guard_symbol = strtrim(tok{1});
            guarded_info.active_branch = strtrim(tok{2});
            guarded_info.inactive_branch = strtrim(tok{5});
            guarded_info.guard_value = str2double(tok{4});
        end
    end
    if isfield(rel, 'consistency_check_result') && isstruct(rel.consistency_check_result)
        cc = rel.consistency_check_result;
        if isfield(cc, 'note')
            guarded_info.raw_note = cc.note;
        end
        if isfield(cc, 'method')
            guarded_info.raw_method = cc.method;
        end
    end
end

function bidir_info = infer_identity_bidir_info(rel)
    bidir_info = struct( ...
        'source_symbol', '', ...
        'target_symbol', '', ...
        'pair_symbols', {{ }}, ...
        'coupling_kind', 'bidirectional', ...
        'raw_expression', '', ...
        'raw_sigma', '', ...
        'raw_note', '', ...
        'raw_method', '');

    if isfield(rel, 'source_symbol')
        bidir_info.source_symbol = rel.source_symbol;
    end
    if isfield(rel, 'target_symbol')
        bidir_info.target_symbol = rel.target_symbol;
    end
    if ~isempty(bidir_info.source_symbol) && ~isempty(bidir_info.target_symbol)
        bidir_info.pair_symbols = {bidir_info.source_symbol, bidir_info.target_symbol};
    end
    if isfield(rel, 'expression')
        bidir_info.raw_expression = rel.expression;
    end
    if isfield(rel, 'upr_sigma')
        bidir_info.raw_sigma = rel.upr_sigma;
    end
    if isfield(rel, 'consistency_check_result') && isstruct(rel.consistency_check_result)
        cc = rel.consistency_check_result;
        if isfield(cc, 'note')
            bidir_info.raw_note = cc.note;
        end
        if isfield(cc, 'method')
            bidir_info.raw_method = cc.method;
        end
    end
end

function identity_info = infer_identity_info(rel)
    identity_info = struct( ...
        'source_symbol', '', ...
        'target_symbol', '', ...
        'coupling_kind', 'direct', ...
        'direction', 'source_to_target', ...
        'raw_expression', '', ...
        'raw_sigma', '', ...
        'raw_note', '', ...
        'raw_method', '');

    if isfield(rel, 'source_symbol')
        identity_info.source_symbol = rel.source_symbol;
    end
    if isfield(rel, 'target_symbol')
        identity_info.target_symbol = rel.target_symbol;
    end
    if isfield(rel, 'expression')
        identity_info.raw_expression = rel.expression;
    end
    if isfield(rel, 'upr_sigma')
        identity_info.raw_sigma = rel.upr_sigma;
    end
    if isfield(rel, 'consistency_check_result') && isstruct(rel.consistency_check_result)
        cc = rel.consistency_check_result;
        if isfield(cc, 'note')
            identity_info.raw_note = cc.note;
        end
        if isfield(cc, 'method')
            identity_info.raw_method = cc.method;
        end
    end
end

function Z_proj = project_relation_view(Z, scenario_symbols, selected_symbols)
    row_indices = zeros(1, numel(selected_symbols));
    for i = 1:numel(selected_symbols)
        idx = find(strcmp(scenario_symbols, selected_symbols{i}), 1, 'first');
        if isempty(idx)
            error('build_relation_dispatch:MissingSymbol', ...
                'Symbol "%s" not found in the scenario symbol list.', selected_symbols{i});
        end
        row_indices(i) = idx;
    end

    c_proj = Z.c(row_indices, :);
    G_proj = Z.G(row_indices, :);

    if isempty(Z.A) && isempty(Z.b)
        Z_proj = conZonotope(c_proj, G_proj);
    else
        Z_proj = conZonotope(c_proj, G_proj, Z.A, Z.b);
    end
end

function Z_proj = project_symbol_view(Z, scenario_symbols, selected_symbol)
    idx = find(strcmp(scenario_symbols, selected_symbol), 1, 'first');
    if isempty(idx)
        error('build_relation_dispatch:MissingSymbol', ...
            'Symbol "%s" not found in the scenario symbol list.', selected_symbol);
    end

    c_proj = Z.c(idx, :);
    G_proj = Z.G(idx, :);

    cz_assert_rows(Z.A, 'src/propcore/build_relation_dispatch.m:435');   % OD2b B4: unreached on v2, unfixed by design; loud if an m x 0 block arrives
    if isempty(Z.A) && isempty(Z.b)
        Z_proj = conZonotope(c_proj, G_proj);
    else
        Z_proj = conZonotope(c_proj, G_proj, Z.A, Z.b);
    end
end

function Z_new = affine_branch_selection(Z_source, Z_target, F, f)
    %#ok<INUSD>
    Z_new = CS_Types.affineMap_cPZ(Z_source, F, f);
end

function constraint_info = infer_constraint_info(rel)
    constraint_info = struct( ...
        'threshold', [], ...
        'threshold_source', '', ...
        'bound_kind', '', ...
        'margin', [], ...
        'margin_source', '', ...
        'raw_note', '', ...
        'raw_method', '');

    if ~isfield(rel, 'consistency_check_result')
        return;
    end
    cc = rel.consistency_check_result;
    if isstruct(cc)
        candidates = {};
        if isfield(cc, 'note') && ~isempty(cc.note)
            constraint_info.raw_note = cc.note;
            candidates{end+1} = cc.note; %#ok<AGROW>
        end
        if isfield(cc, 'method') && ~isempty(cc.method)
            constraint_info.raw_method = cc.method;
            candidates{end+1} = cc.method; %#ok<AGROW>
        end
        for i = 1:numel(candidates)
            tok = regexp(candidates{i}, 'threshold\s*=\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)', 'tokens', 'once');
            if ~isempty(tok)
                constraint_info.threshold = str2double(tok{1});
                constraint_info.threshold_source = candidates{i};
                break;
            end
        end

        margin_tok = regexp(constraint_info.raw_note, '(upper|lower)\s+margin\s*=\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)', 'tokens', 'once');
        if ~isempty(margin_tok)
            constraint_info.bound_kind = lower(margin_tok{1});
            constraint_info.margin = str2double(margin_tok{2});
            constraint_info.margin_source = constraint_info.raw_note;
        end

        if isempty(constraint_info.bound_kind)
            op = '';
            if isfield(rel, 'operator')
                op = rel.operator;
            end
            if contains(op, '<')
                constraint_info.bound_kind = 'upper';
            elseif contains(op, '>')
                constraint_info.bound_kind = 'lower';
            end
        end
    end
end

function disamb_info = infer_disambiguation_info(rel)
    disamb_info = struct( ...
        'candidate_labels', {{}}, ...
        'candidate_values', [], ...
        'candidate_count', 0, ...
        'raw_expression', '', ...
        'raw_sigma', '', ...
        'raw_note', '', ...
        'raw_method', '');

    if isfield(rel, 'expression')
        disamb_info.raw_expression = rel.expression;
    end
    if isfield(rel, 'upr_sigma')
        disamb_info.raw_sigma = rel.upr_sigma;
    end

    if isfield(rel, 'consistency_check_result') && isstruct(rel.consistency_check_result)
        cc = rel.consistency_check_result;
        if isfield(cc, 'note')
            disamb_info.raw_note = cc.note;
        end
        if isfield(cc, 'method')
            disamb_info.raw_method = cc.method;
        end
    end

    text_sources = {disamb_info.raw_sigma, disamb_info.raw_note, disamb_info.raw_method};
    labels = {};
    values = [];
    for i = 1:numel(text_sources)
        txt = text_sources{i};
        if isempty(txt)
            continue;
        end
        toks = regexp(txt, '([A-Za-z0-9_]+)\s*=\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)', 'tokens');
        for t = 1:numel(toks)
            pair = toks{t};
            labels{end+1} = pair{1}; %#ok<AGROW>
            values(end+1) = str2double(pair{2}); %#ok<AGROW>
        end
    end

    [labels, unique_idx] = unique(labels, 'stable');
    values = values(unique_idx);

    if isempty(values) && ~isempty(disamb_info.raw_expression)
        toks = regexp(disamb_info.raw_expression, '=\s*([A-Za-z0-9_]+)\s*\(', 'tokens', 'once');
        if ~isempty(toks)
            labels = {toks{1}};
            values = 0;
        end
    end

    disamb_info.candidate_labels = labels;
    disamb_info.candidate_values = values;
    disamb_info.candidate_count = numel(values);
end

function [coeff, offset] = affine_params(rel, c_global, symbols, src_idx)
%AFFINE_PARAMS Exact constant coefficient/offset for an affine relation.
    coeff = 1.0;
    offset = 0.0;
    if isfield(rel, 'affine_coeff') && ~isempty(rel.affine_coeff) ...
            && isfinite(rel.affine_coeff)
        coeff = double(rel.affine_coeff);
    else
        require_nonaffine_module(rel);
        a = try_eval_jacobian( ...
            rel.expression, symbols, c_global, src_idx, rel.source_symbol);
        if ~isnan(a)
            coeff = a;
        else
            % OD2b B6: no declared affine_coeff and no computable slope. The
            % former result was the unit placeholder coeff = 1.0. It is not
            % reached on the 27 subjects (16 of 16 'affine' relations declare
            % affine_coeff); reaching it is an error, never a slope of 1.
            od2b_census('placeholder:affine_unit', '%s: %s', rel.id, rel.expression);
            error('mmscore:dispatch:unitPlaceholder', ...
                  'relation %s (%s -> %s): affine relation with no affine_coeff and no computable slope', ...
                  rel.id, rel.source_symbol, rel.target_symbol);
        end
    end
    if isfield(rel, 'affine_offset') && ~isempty(rel.affine_offset) ...
            && isfinite(rel.affine_offset)
        offset = double(rel.affine_offset);
    end
end

function [v, constraint_info] = declared_rule_bound(rel, Z_target, tgt_idx, global_widths, constraint_info)
%DECLARED_RULE_BOUND  The value a rule edge is checked against: the declared
%   value of its bound element (the relation's target), which must be a point.
%   An explicit "threshold=<num>" in the relation's note must agree with it.
%   Never a substitute: a missing, non-point or conflicting bound is an error.
    if isempty(tgt_idx)
        error('mmscore:dispatch:ruleBoundMissing', ...
              'rule %s: bound element %s is not a scenario symbol', rel.id, rel.target_symbol);
    end
    if global_widths(tgt_idx) ~= 0
        error('mmscore:dispatch:ruleBoundNotPoint', ...
              'rule %s: bound element %s has width %g; a rule bound must be a point', ...
              rel.id, rel.target_symbol, global_widths(tgt_idx));
    end
    v = Z_target.c(tgt_idx);
    thr = constraint_info.threshold;
    if ~isempty(thr) && abs(thr - v) > 1e-12 * max(1, abs(v))
        error('mmscore:dispatch:ruleBoundConflict', ...
              'rule %s: note threshold %.17g differs from the declared bound %s = %.17g', ...
              rel.id, thr, rel.target_symbol, v);
    end
    agrees = '';
    if ~isempty(thr), agrees = sprintf(' (agrees with note threshold %.17g)', thr); end
    constraint_info.threshold = v;
    constraint_info.threshold_source = sprintf('declared bound %s = %.17g%s', rel.target_symbol, v, agrees);
end

function d = rule_direction(rel)
%RULE_DIRECTION  'le' for source <= bound, 'ge' for source >= bound; else error.
    op = ''; if isfield(rel, 'operator'), op = rel.operator; end
    switch op
        case '<=', d = 'le';
        case '>=', d = 'ge';
        otherwise
            error('mmscore:dispatch:ruleDirection', ...
                  'rule %s: operator "%s" is not <= or >=', rel.id, op);
    end
end

function require_nonaffine_module(rel)
%REQUIRE_NONAFFINE_MODULE Guard entry into the optional nonaffine module.
    if exist('apply_conservative_remainder', 'file') ~= 2
        rid = '';
        if isfield(rel, 'id')
            rid = rel.id;
        end
        error('build_relation_dispatch:nonaffineModuleMissing', ...
            ['Relation %s (%s) is non-affine, but the optional nonaffine/ ' ...
             'linearization module is not on the MATLAB path.\n' ...
             'The core approach is affine-only. To linearize non-affine ' ...
             'relations, add the nonaffine/ folder to the path (it is included ' ...
             'by startup.m). See nonaffine/README.md.'], rid, rel.upr_type);
    end
end

function s = parse_sum_expression(rel, scenario_symbols)
%PARSE_SUM_EXPRESSION  Parse `target = +/- s1 +/- s2 ...` into signed terms.
%
%   Returns [] unless ALL of the following hold, so that anything it cannot
%   read with certainty falls through to the existing two-symbol behaviour:
%     * the expression contains exactly one '=';
%     * the left-hand side is exactly the relation's target symbol;
%     * the right-hand side is a sum/difference of terms, each a symbol in
%       scenario_symbols with an OPTIONAL non-negative numeric coefficient
%       (`2*y`, `2y` and `y` all read; quotients, powers, calls and bare
%       numeric terms do not);
%     * the relation's own source symbol is among those terms;
%     * at least two terms (a single term IS a plain identity, already correct).
%
%   On success: s.syms is a cell of symbol names, s.coeffs the matching SIGNED
%   coefficients, and s.signs their signs. s.signs is retained so that callers
%   which only need the orientation keep reading the same field; every caller
%   that forms a row or a transform must use s.coeffs, because a coefficient
%   whose magnitude is not 1 is exactly what s.signs cannot express.
    s = [];
    if ~isfield(rel, 'expression') || isempty(rel.expression), return; end
    ex = strtrim(rel.expression);
    parts = strsplit(ex, '=');
    if numel(parts) ~= 2, return; end
    lhs = strtrim(parts{1});
    if ~strcmp(lhs, rel.target_symbol), return; end

    rhs = strtrim(parts{2});
    % `*` is now permitted, but only between a number and a symbol (checked
    % per token below). Quotients, powers and calls remain rejected outright.
    if any(ismember(rhs, '/^()')), return; end

    rhs_ns = regexprep(rhs, '\s', '');
    [toks, mtch] = regexp(rhs_ns, ...
        '([+-]?)(\d+(?:\.\d+)?)?(\*?)([A-Za-z_]\w*)', 'tokens', 'match');
    if numel(toks) < 2, return; end
    % Every character of the right-hand side must be accounted for by the
    % token scan; otherwise something was silently skipped.
    if ~strcmp(strjoin(mtch, ''), rhs_ns), return; end

    syms = {}; coeffs = [];
    for i = 1:numel(toks)
        sg = 1;
        if strcmp(toks{i}{1}, '-'), sg = -1; end
        numtxt = toks{i}{2};
        startxt = toks{i}{3};
        nm = toks{i}{4};
        % a `*` with no number in front of it is a PRODUCT OF SYMBOLS (`x*y`),
        % which this parser must not read as a sum
        if ~isempty(startxt) && isempty(numtxt), return; end
        mag = 1;
        if ~isempty(numtxt)
            mag = str2double(numtxt);
            if ~isfinite(mag), return; end
        end
        if ~any(strcmp(scenario_symbols, nm)), return; end
        syms{end+1} = nm;   coeffs(end+1) = sg * mag;   %#ok<AGROW>
    end
    if ~any(strcmp(syms, rel.source_symbol)), return; end

    s = struct('syms', {syms}, 'coeffs', coeffs, 'signs', sign(coeffs));
end


function [alpha, alpha_info] = coupling_coefficient(rel, Z_source, scenario_symbols, src_idx, tgt_idx)
%COUPLING_COEFFICIENT  The coupling coefficient of a parametric or structural
%   relation. The declared full-precision affine_coeff is the spec and is read
%   when present. Otherwise it is derived from the expression
%   (compute_coupling_alpha). If that yields nothing, the relation is
%   UNDEFINED: this raises mmscore:dispatch:undefinedCoefficient with the reason,
%   and no substitute coefficient is used. runScenario records the relation as
%   'error' and fails the run; ancestor_state marks the element 'unmodelled'.
    if isfield(rel, 'affine_coeff') && ~isempty(rel.affine_coeff) ...
            && isscalar(rel.affine_coeff) && isfinite(rel.affine_coeff)
        alpha = double(rel.affine_coeff);
        alpha_info = struct('method', 'declared_affine_coeff', ...
                            'unresolved', {{}}, 'is_nominal', false);
        return;
    end
    [alpha, alpha_info] = compute_coupling_alpha( ...
        rel, Z_source.c, scenario_symbols, src_idx, tgt_idx);
    if isnan(alpha)
        error('mmscore:dispatch:undefinedCoefficient', ...
              'relation %s (%s -> %s): coupling coefficient undefined: %s', ...
              rel.id, rel.source_symbol, rel.target_symbol, alpha_info.reason);
    end
end
