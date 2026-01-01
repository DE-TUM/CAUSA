function m = model_of(scenario, element_symbol)
%MODEL_OF  Element -> owning-model metadata lookup (Phase-4, metadata only).
%
%   m = model_of(scenario, element_symbol)
%
%   Returns the model that owns an element, from the model association already
%   captured at load time on scenario.uncertainties (each carries .model_index,
%   .model_id, .model_name — set by collect_elements/load_mms_scenario from the
%   element definitions). This is pure plumbing exposing existing metadata to
%   the rule layer.
%
%   m has fields:
%     .index : model index (1-based)
%     .id    : model id string (e.g. 'M3')
%     .name  : model name string (e.g. 'Assembly Clearance Model')
%     .symbol: the queried element symbol
%
%   Errors if the symbol is not an element of the scenario.
%
%   OUT OF SCOPE (deliberately NOT provided here): no model-level rule
%   primitive, no `scope: model` field, no aggregated-set measure, and no
%   enforcement keyed on models. Enforcement stays element/symbol-level
%   (check_allowed). This function only reports which model an element lives in.

    if isstring(element_symbol) && isscalar(element_symbol)
        element_symbol = char(element_symbol);
    end
    if ~isstruct(scenario) || ~isfield(scenario, 'uncertainties')
        error('model_of:badScenario', ...
            'Expected a loaded scenario struct with a .uncertainties field.');
    end

    u = scenario.uncertainties;
    idx = find(strcmp({u.symbol}, element_symbol), 1, 'first');
    if isempty(idx)
        error('model_of:unknownSymbol', ...
            'Element symbol "%s" is not defined in this scenario.', element_symbol);
    end

    m = struct();
    m.index  = u(idx).model_index;
    m.id     = u(idx).model_id;
    m.name   = u(idx).model_name;
    m.symbol = element_symbol;
end
