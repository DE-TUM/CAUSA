function assert_numeric_operands(rel, scenario)
%ASSERT_NUMERIC_OPERANDS  Raise-on-numeric-use guard for text-label
%   fixed_values (OD2 decision 2, eval_fix/od2/PREREG.md §1.6). A relation
%   other than a guarded UPR that reads or writes an element marked
%   non_numeric (as source, target, or a symbol of its expression) raises
%   mmscore:dispatch:nonNumericOperand. No substitute value is ever used.
    if isfield(rel, 'upr_type') && strcmpi(rel.upr_type, 'guarded'), return; end
    if ~isfield(scenario.uncertainties, 'non_numeric'), return; end
    nn = arrayfun(@(u) isequal(u.non_numeric, true), scenario.uncertainties);
    if ~any(nn), return; end
    labels = {scenario.uncertainties(nn).symbol};
    names = {rel.source_symbol, rel.target_symbol};
    if isfield(rel, 'expression') && ischar(rel.expression)
        names = [names, regexp(rel.expression, '[A-Za-z_]\w*', 'match')];
    end
    hit = intersect(labels, names);
    if ~isempty(hit)
        error('mmscore:dispatch:nonNumericOperand', ...
            'relation %s uses %s, a text-label fixed_value, as a number (no substitute value is used)', ...
            rel.id, strjoin(hit, ', '));
    end
end
