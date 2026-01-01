function scenario = load_mms_scenario(json_path, scenario_id)
% LOAD_MMS_SCENARIO  Normalise an MMS JSON scenario into framework inputs.
%
% scenario = load_mms_scenario(json_path, scenario_id)
%
% The loader returns a struct with:
%   .meta
%   .raw
%   .symbols
%   .global_center
%   .uncertainties
%   .model_defs
%   .trace_model_def
%   .relations
%   .col_ranges
%   .element_index_by_id
%   .element_index_by_symbol
%   .model_index_by_id
%
% This first version is intentionally conservative:
%   - It supports scalar-valued elements, which matches the automotive MMS
%     scenarios in data/CPS-MMS-dataset.
%   - Binary logical sets are relaxed to an interval conZonotope approximation.
%   - Each unique element symbol becomes one coordinate in a shared global
%     state space so that model_aggregation can stack the resulting sets.

    if nargin < 2
        scenario_id = '';
    end

    assert(exist(json_path, 'file') == 2, ...
        'load_mms_scenario:FileNotFound', ...
        'JSON file not found: %s', json_path);

    raw_data = jsondecode(fileread(json_path));
    scenario_json = select_scenario_entry(raw_data, scenario_id, json_path);

    scenario = struct();
    scenario.raw = scenario_json;
    scenario.meta = extract_meta(scenario_json, json_path);

    % jsondecode returns a CELL array (not a struct array) whenever the objects
    % in a JSON array differ in field names OR in field ORDER. Key order is
    % semantically meaningless in JSON, so a producer that emits the same fields
    % in a different order — or omits an inapplicable optional field instead of
    % writing null — is still valid input. Normalise here so the rest of the
    % loader sees one shape regardless of serialisation convention.
    % See as_struct_array.
    models_json = as_struct_array(scenario_json.models, ...
        struct('id', '', 'name', ''));

    % Collect unique element symbols in order of first appearance across models.
    [elements, symbols, element_index_by_id, element_index_by_symbol, ...
        model_index_by_id] = collect_elements(models_json);

    n = numel(symbols);
    global_center = zeros(n, 1);
    local_generators = cell(1, n);
    local_A = cell(1, n);
    local_b = cell(1, n);
    approximations = cell(1, n);

    % First pass: collect the scalar local uncertainty data and build the
    % shared global center vector.
    for i = 1:n
        elem = elements{i};
        [c_local, G_local, A_local_i, b_local_i, approximation] = normalize_element_entry(elem);

        if ~isscalar(c_local)
            error('load_mms_scenario:ScalarOnly', ...
                ['Element "%s" is not scalar-valued in this first loader version. ' ...
                 'Extend load_mms_scenario to vector-valued elements if needed.'], ...
                elem.symbol);
        end

        global_center(i) = c_local;
        local_generators{i} = reshape(double(G_local), 1, []);
        local_A{i} = A_local_i;
        local_b{i} = b_local_i;
        approximations{i} = approximation;
    end

    % ---- Declared source correlations (optional; SEMANTICS.md §12) ----------
    % Restructures the generator columns of participating sources into a
    % private part and one shared-copy column per correlation, preserving each
    % source's own extent. Wholly inert when the scenario carries no
    % `correlations` field: local_generators and local_A come back untouched.
    element_ids = cell(1, n);
    for i = 1:n
        element_ids{i} = get_field_or_default(elements{i}, 'id', '');
    end
    if has_content(scenario_json, 'correlations')
        corr_raw = as_struct_array(scenario_json.correlations, ...
            struct('id', '', 'sources', {{}}, 'rho', 0, 'sign', 1));
    else
        corr_raw = struct([]);
    end
    [correlations, corr_plan] = parse_correlations(corr_raw, symbols, ...
        element_ids, local_generators, local_A);
    if corr_plan.touched
        local_generators = corr_plan.local_generators;
        local_A          = corr_plan.local_A;
    end

    % Second pass: build each global uncertainty around the same shared center.
    uncertainties = repmat(struct( ...
        'name', '', ...
        'symbol', '', ...
        'element_id', '', ...
        'model_id', '', ...
        'model_name', '', ...
        'model_index', [], ...
        'unit', '', ...
        'uncertainty_type', '', ...
        'approximation', '', ...
        'global_row', [], ...
        'generator_columns', [], ...
        'non_numeric', false, ...
        'label', '', ...
        'Z', []), n, 1);
    col_ranges = cell(1, n);

    gen_cursor = 1;
    for i = 1:n
        elem = elements{i};
        G_local = local_generators{i};
        A_local = local_A{i};
        b_local = local_b{i};

        n_gen = size(G_local, 2);
        G_global = zeros(n, n_gen);
        if n_gen > 0
            G_global(i, :) = G_local;
        end

        if isempty(A_local) || isempty(b_local)
            Z = conZonotope(global_center, G_global);
        else
            % Name the element before CORA reports an anonymous dimension
            % mismatch. Anything that rewrites an element's generator columns
            % -- the correlation construct is the first such thing -- has to
            % widen its constraint block by the same amount, and this says so.
            if size(A_local, 2) ~= n_gen
                error('load_mms_scenario:ConstraintWidth', ...
                    ['Element "%s": constraint matrix has %d columns but the ' ...
                     'generator matrix has %d. A and G must agree in width.'], ...
                    elem.symbol, size(A_local, 2), n_gen);
            end
            Z = conZonotope(global_center, G_global, double(A_local), double(b_local));
        end

        if n_gen == 0
            col_ranges{i} = [gen_cursor, gen_cursor - 1];
        else
            col_ranges{i} = [gen_cursor, gen_cursor + n_gen - 1];
            gen_cursor = gen_cursor + n_gen;
        end

        uncertainties(i).name = elem.name;
        uncertainties(i).symbol = elem.symbol;
        uncertainties(i).element_id = elem.id;
        uncertainties(i).model_id = elem.model_id;
        uncertainties(i).model_name = elem.model_name;
        uncertainties(i).model_index = elem.model_index;
        uncertainties(i).unit = get_field_or_default(elem, 'unit', '');
        if has_content(elem, 'uncertainty')
            uncertainties(i).uncertainty_type = get_field_or_default(elem.uncertainty, 'type', '');
        else
            uncertainties(i).uncertainty_type = 'fixed_value';
        end
        uncertainties(i).approximation = approximations{i};
        if strcmp(approximations{i}, 'non_numeric_label')
            % OD2 decision 2: a text label, never a number (assert_numeric_operands)
            uncertainties(i).non_numeric = true;
            uncertainties(i).label = char(elem.fixed_value);
        end
        uncertainties(i).global_row = i;
        uncertainties(i).generator_columns = col_ranges{i};
        % FACTOR IDENTITY, minted exactly once, here.
        %
        % Every generator column in the scenario is allocated a unique global
        % index by gen_cursor above, so that index already IS a stable identity
        % for the factor -- it just was never used as one. gen_ids labels the
        % columns of THIS element's Z with their global indices, and every
        % later operation carries the labels rather than re-minting.
        %
        % Why it matters: mms.rep.CZ.stack aligns on SHARED ids and stacks
        % unshared columns block-diagonally (core API.md:129). Fresh ids at
        % every conversion -- what mmscore.adapt.toCZ did -- make one physical
        % factor reaching two models look like two independent factors, which
        % over-approximates and forfeits the exactness SEMANTICS.md 12 needs.
        if n_gen == 0
            uncertainties(i).gen_ids = zeros(1, 0);
        else
            uncertainties(i).gen_ids = col_ranges{i}(1):col_ranges{i}(2);
        end
        assert(numel(uncertainties(i).gen_ids) == size(Z.G, 2), ...
            'load_mms_scenario:IdWidth', ...
            ['Element "%s": %d factor ids for %d generator columns. The id ' ...
             'vector labels the columns of G and must have one entry each.'], ...
            elem.symbol, numel(uncertainties(i).gen_ids), size(Z.G, 2));
        uncertainties(i).Z = Z;
    end

    % ---- The cross-element constraint rows, in GLOBAL column coordinates ----
    % This is the container the scenario struct previously had no place for:
    % every constraint used to be confined to one element's own block. One row
    % per declared correlation, xi_shared_i - sign*xi_shared_j = 0.
    correlation_rows = struct('A', [], 'b', []);
    if ~isempty(correlations)
        n_cols_global = gen_cursor - 1;
        A_corr = zeros(numel(correlations), n_cols_global);
        b_corr = zeros(numel(correlations), 1);
        for k = 1:numel(correlations)
            ii = correlations(k).source_idx(1);
            jj = correlations(k).source_idx(2);
            gi = col_ranges{ii}(1) + corr_plan.shared_local_col(k, 1) - 1;
            gj = col_ranges{jj}(1) + corr_plan.shared_local_col(k, 2) - 1;
            A_corr(k, gi) = 1;
            A_corr(k, gj) = -correlations(k).sign;
        end
        correlation_rows.A = A_corr;
        correlation_rows.b = b_corr;
    end

    % Build model definitions in the format expected by model_aggregation.
    models = models_json;
    model_defs = repmat(struct('id', '', 'name', '', 'uses', {{}}, 'element_ids', {{}}), numel(models), 1);
    for m = 1:numel(models)
        model_elements = get_model_elements(models(m));
        model_symbols = cell(1, numel(model_elements));
        model_names = cell(1, numel(model_elements));
        model_element_ids = cell(1, numel(model_elements));
        for e = 1:numel(model_elements)
            model_symbols{e} = model_elements{e}.symbol;
            model_names{e} = model_elements{e}.name;
            model_element_ids{e} = model_elements{e}.id;
        end
        model_defs(m).id = models(m).id;
        model_defs(m).name = models(m).name;
        model_defs(m).uses = model_names;
        model_defs(m).element_ids = model_element_ids;
        model_defs(m).symbol_uses = model_symbols;
    end

    trace_model_def = struct();
    trace_model_def.id = 'GLOBAL_TRACE';
    trace_model_def.name = 'GLOBAL_TRACE';
    trace_model_def.uses = {uncertainties.name};
    trace_model_def.element_ids = cellfun(@(e) e.id, elements, 'UniformOutput', false);
    trace_model_def.symbol_uses = symbols;

    % Normalise to a struct array (see as_struct_array). The defaults below are
    % exactly the ones the get_field_or_default calls in the loop already use,
    % so a relation that OMITS an optional field and one that writes it as null
    % are indistinguishable downstream.
    relations_json = as_struct_array(scenario_json.consistency_relations, struct( ...
        'operator', '', ...
        'expression', '', ...
        'description', '', ...
        'upr_description', '', ...
        'upr_sigma', '', ...
        'operator_note', '', ...
        'affine_coeff', [], ...
        'affine_offset', [], ...
        'consistency_check_result', struct()));

    relations = repmat(struct( ...
        'id', '', ...
        'upr_type', '', ...
        'operator', '', ...
        'expression', '', ...
        'description', '', ...
        'upr_description', '', ...
        'upr_sigma', '', ...
        'operator_note', '', ...
        'source_element_id', '', ...
        'source_symbol', '', ...
        'source_model_id', '', ...
        'source_model_name', '', ...
        'source_model_index', [], ...
        'target_element_id', '', ...
        'target_symbol', '', ...
        'target_model_id', '', ...
        'target_model_name', '', ...
        'target_model_index', [], ...
        'affine_coeff', [], ...
        'affine_offset', [], ...
        'consistency_check_result', struct()), numel(relations_json), 1);

    for r = 1:numel(relations_json)
        rel = relations_json(r);
        src_elem = element_index_by_id(rel.from_element_id);
        tgt_elem = element_index_by_id(rel.to_element_id);

        relations(r).id = rel.id;
        relations(r).upr_type = rel.upr_type;
        relations(r).operator = get_field_or_default(rel, 'operator', '');
        relations(r).expression = get_field_or_default(rel, 'expression', '');
        relations(r).description = get_field_or_default(rel, 'description', '');
        relations(r).upr_description = get_field_or_default(rel, 'upr_description', '');
        relations(r).upr_sigma = get_field_or_default(rel, 'upr_sigma', '');
        relations(r).operator_note = get_field_or_default(rel, 'operator_note', '');
        relations(r).source_element_id = rel.from_element_id;
        relations(r).source_symbol = src_elem.symbol;
        relations(r).source_model_id = src_elem.model_id;
        relations(r).source_model_name = src_elem.model_name;
        relations(r).source_model_index = src_elem.model_index;
        relations(r).target_element_id = rel.to_element_id;
        relations(r).target_symbol = tgt_elem.symbol;
        relations(r).target_model_id = tgt_elem.model_id;
        relations(r).target_model_name = tgt_elem.model_name;
        relations(r).target_model_index = tgt_elem.model_index;
        % Producers disagree on whether a scalar affine coefficient is written
        % as a JSON number or a 1-element array: the committed corpus writes
        % null everywhere, the rebuild writes affine_coeff as [x] and
        % affine_offset as x. jsondecode collapses BOTH to a 1x1 double, so no
        % coercion is needed and none is applied. Assert rather than index: a
        % silent (1) would quietly discard the tail of a genuine multi-element
        % coefficient, which this scalar-element loader cannot represent anyway.
        relations(r).affine_coeff = assert_scalar_affine( ...
            get_field_or_default(rel, 'affine_coeff', []), 'affine_coeff', rel.id);
        relations(r).affine_offset = assert_scalar_affine( ...
            get_field_or_default(rel, 'affine_offset', []), 'affine_offset', rel.id);
        relations(r).consistency_check_result = get_field_or_default(rel, 'consistency_check_result', struct());
    end

    scenario.meta.num_models = numel(models);
    scenario.meta.num_elements = numel(symbols);
    scenario.meta.num_relations = numel(relations);

    scenario.symbols = symbols;
    scenario.global_center = global_center;
    scenario.uncertainties = uncertainties;
    scenario.model_defs = model_defs;
    scenario.trace_model_def = trace_model_def;
    scenario.relations = relations;
    scenario.col_ranges = col_ranges;
    scenario.correlations = correlations;
    scenario.correlation_rows = correlation_rows;
    scenario.element_index_by_id = element_index_by_id;
    scenario.element_index_by_symbol = element_index_by_symbol;
    scenario.model_index_by_id = model_index_by_id;
end

function scenario_json = select_scenario_entry(raw_data, scenario_id, json_path)
    if isstruct(raw_data) && numel(raw_data) == 1 && isfield(raw_data, 'scenario_id')
        scenario_json = raw_data;
        if ~isempty(scenario_id) && ~strcmp(scenario_json.scenario_id, scenario_id)
            error('load_mms_scenario:ScenarioMismatch', ...
                'Requested scenario_id "%s" but file contains "%s".', ...
                scenario_id, scenario_json.scenario_id);
        end
        return;
    end

    if isempty(scenario_id)
        scenario_json = raw_data(1);
        return;
    end

    idx = [];
    for i = 1:numel(raw_data)
        if isfield(raw_data(i), 'scenario_id') && strcmp(raw_data(i).scenario_id, scenario_id)
            idx = i;
            break;
        end
    end

    if isempty(idx)
        error('load_mms_scenario:ScenarioNotFound', ...
            'Scenario "%s" not found in JSON file %s.', scenario_id, json_path);
    end

    scenario_json = raw_data(idx);
end

function meta = extract_meta(scenario_json, json_path)
    meta = struct();
    meta.json_path = json_path;
    meta.scenario_id = get_field_or_default(scenario_json, 'scenario_id', '');
    meta.name = get_field_or_default(scenario_json, 'name', '');
    meta.description = get_field_or_default(scenario_json, 'description', '');
    meta.domain = infer_domain_from_path(json_path);
end

function domain = infer_domain_from_path(json_path)
    [~, file_name, ~] = fileparts(json_path);
    domain = regexprep(file_name, '_mms$', '');
end

function [elements, symbols, element_index_by_id, element_index_by_symbol, model_index_by_id] = collect_elements(models)
    elements = {};
    symbols = {};
    seen_symbols = containers.Map('KeyType', 'char', 'ValueType', 'double');
    element_index_by_id = containers.Map('KeyType', 'char', 'ValueType', 'any');
    element_index_by_symbol = containers.Map('KeyType', 'char', 'ValueType', 'any');
    model_index_by_id = containers.Map('KeyType', 'char', 'ValueType', 'double');

    for m = 1:numel(models)
        model_index_by_id(models(m).id) = m;
        model_elements = get_model_elements(models(m));
        for e = 1:numel(model_elements)
            elem = model_elements{e};
            elem.model_id = models(m).id;
            elem.model_name = models(m).name;
            elem.model_index = m;
            element_index_by_id(elem.id) = elem;
            element_index_by_symbol(elem.symbol) = elem;
            if ~isKey(seen_symbols, elem.symbol)
                seen_symbols(elem.symbol) = numel(symbols) + 1;
                symbols{end+1} = elem.symbol; %#ok<AGROW>
                elements{end+1} = elem; %#ok<AGROW>
            end
        end
    end
end

function elements = get_model_elements(model)
% Third jsondecode site (see as_struct_array). Elements are homogeneous in
% today's corpora, but the failure mode is silent and order-dependent: the
% moment one element type gains an optional field — or a producer reorders
% keys — this becomes a cell array and every elem.<field> downstream breaks.
% No per-field defaults: normalize_element_entry dispatches on PRESENCE of
% `uncertainty` vs `fixed_value`, so filling those with a placeholder would
% change which branch is taken. Its guards use has_content (present AND
% non-empty) so a normalised-in [] reads as absent, exactly as before.
    elements = num2cell(as_struct_array(model.elements));
end


function tf = has_content(s, field_name)
%HAS_CONTENT  Field is present AND carries something. as_struct_array has to
%   give every element the union of field names, so "absent" arrives as an
%   empty value; presence alone no longer implies the field was authored.
    tf = isstruct(s) && isfield(s, field_name) && ~isempty(s.(field_name));
end

function [c_local, G_local, A_local, b_local, approximation] = normalize_element_entry(entry)
    approximation = '';

    if has_content(entry, 'uncertainty')
        uncertainty = entry.uncertainty;
        if has_content(uncertainty, 'zonotope')
            z = uncertainty.zonotope;
        else
            z = uncertainty;
        end
    elseif has_content(entry, 'fixed_value')
        % The declared value IS the element's centre (a point: no generators).
        % Until 2026-09-30 this was c_local = 0, discarding the value -- every
        % rule bound (brake c_max 54, cubesat T_max 50, ...) and deltaiot
        % SNR_m4_gw loaded at 0 (eval_fix/SUBSTITUTE_AUDIT.md A1).
        c_local = entry.fixed_value;
        if (ischar(c_local) && ~isempty(strtrim(c_local))) || (isstring(c_local) && isscalar(c_local) && strlength(c_local) > 0)
            % OD2 decision 2: a TEXT LABEL does not raise at load and is not
            % loaded as a number. It is marked non_numeric; the centre below is
            % a PLACEHOLDER (CORA rejects NaN) that no computation may read:
            % assert_numeric_operands raises on every non-guarded relation that
            % touches it, and delivered_extent returns NaN for it (amendment O2).
            c_local = 0;
            G_local = zeros(1, 0);
            A_local = [];
            b_local = [];
            approximation = 'non_numeric_label';
            return;
        end
        if ~(isnumeric(c_local) && isscalar(c_local) && isfinite(c_local))
            error('load_mms_scenario:BadFixedValue', ...
                  'fixed_value must be a finite scalar number.');
        end
        c_local = double(c_local);
        G_local = zeros(1, 0);
        A_local = [];
        b_local = [];
        approximation = 'fixed_value_deterministic_zero_set';
        return;
    else
        error('load_mms_scenario:MissingUncertainty', ...
            'Element "%s" has neither uncertainty nor fixed_value.', entry.symbol);
    end

    if isfield(z, 'type') && strcmpi(z.type, 'logical_zonotope')
        % Relax binary logical uncertainty to a 1D interval approximation.
        c_local = 0.5;
        if isfield(z, 'G_L')
            G_local = 0.5 * reshape(double(z.G_L), 1, []);
        elseif isfield(z, 'G')
            G_local = 0.5 * reshape(double(z.G), 1, []);
        else
            G_local = 0.5;
        end
        A_local = [];
        b_local = [];
        approximation = 'logical_zonotope_relaxed_to_interval';
        return;
    end

    c_local = get_field_or_default(z, 'center', get_field_or_default(z, 'c', []));
    G_local = get_field_or_default(z, 'G', get_field_or_default(z, 'G_L', []));
    A_local = get_field_or_default(z, 'A', []);
    b_local = get_field_or_default(z, 'b', []);

    if isempty(c_local)
        error('load_mms_scenario:MissingCenter', ...
            'Uncertainty is missing a center field.');
    end

    if numel(c_local) > 1
        c_local = c_local(1);
    end

    if isempty(G_local)
        G_local = zeros(1, 0);
    else
        G_local = reshape(double(G_local), 1, []);
    end

    if ~isempty(A_local)
        A_local = double(A_local);
    end
    if ~isempty(b_local)
        b_local = double(b_local);
    end
end

function value = get_field_or_default(s, field_name, default_value)
    if isstruct(s) && isfield(s, field_name)
        value = s.(field_name);
    else
        value = default_value;
    end
end


function value = assert_scalar_affine(value, field_name, relation_id)
%ASSERT_SCALAR_AFFINE  Guard the scalar-affine assumption at the read boundary.
%   Empty (absent / null) passes through untouched. A non-empty value must be
%   scalar: this loader maps each element to ONE coordinate, so a
%   multi-element coefficient has no representation here and silently taking
%   element (1) would change the modelled physics without a trace.
    if isempty(value) || isscalar(value)
        return;
    end
    error('load_mms_scenario:NonScalarAffine', ...
        ['Relation "%s": %s has %d elements (%s); this loader represents ' ...
         'scalar-valued elements only. Extend the loader to vector-valued ' ...
         'elements rather than truncating the coefficient.'], ...
        relation_id, field_name, numel(value), mat2str(size(value)));
end


function out = as_struct_array(x, defaults)
%AS_STRUCT_ARRAY  Normalise a jsondecode result to a homogeneous struct array.
%
%   out = as_struct_array(x)
%   out = as_struct_array(x, defaults)
%
%   MATLAB's jsondecode maps a JSON array of objects to a STRUCT ARRAY only
%   when every object has the same field names in the SAME DECLARATION ORDER.
%   Any other case yields a CELL array of structs, and every `x(i).field`
%   access downstream then fails with "Dot indexing is not supported".
%
%   Both triggers are things a valid producer may legitimately do:
%     - omitting an inapplicable optional field instead of writing null
%       (e.g. affine_coeff on a constraint_based relation);
%     - emitting the same fields in a different order (key order carries no
%       meaning in JSON).
%   Requiring a canonical key order from every producer is not a reasonable
%   contract, so the loader absorbs the variation here instead.
%
%   Every element of `out` carries the UNION of field names seen across `x`,
%   in first-seen order. A field missing from a given object is filled from
%   `defaults` when named there, otherwise with []. Callers pass the same
%   defaults their get_field_or_default calls already use, so an omitted
%   field and an explicit null are indistinguishable downstream.
%
%   A struct array input is returned unchanged (as a column) — this is a
%   no-op on already-homogeneous data, so the committed corpus is untouched.

    if nargin < 2, defaults = struct(); end

    if isstruct(x)
        out = x(:);
        return;
    end
    if isempty(x)
        out = struct([]);
        return;
    end
    if ~iscell(x)
        error('load_mms_scenario:UnexpectedJsonShape', ...
            ['Expected a struct array or cell array of structs from jsondecode, ' ...
             'got %s.'], class(x));
    end

    % Union of field names, in order of first appearance.
    names = {};
    for i = 1:numel(x)
        if ~isstruct(x{i}) || ~isscalar(x{i})
            error('load_mms_scenario:UnexpectedJsonShape', ...
                'Element %d of the JSON array is %s, expected a scalar struct.', ...
                i, class(x{i}));
        end
        fn = fieldnames(x{i});
        for j = 1:numel(fn)
            if ~any(strcmp(names, fn{j}))
                names{end+1} = fn{j}; %#ok<AGROW>
            end
        end
    end

    template = struct();
    for j = 1:numel(names)
        if isfield(defaults, names{j})
            template.(names{j}) = defaults.(names{j});
        else
            template.(names{j}) = [];
        end
    end

    out = repmat(template, numel(x), 1);
    for i = 1:numel(x)
        fn = fieldnames(x{i});
        for j = 1:numel(fn)
            out(i).(fn{j}) = x{i}.(fn{j});
        end
    end
end
