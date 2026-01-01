function roots = root_sources(scenario)
%ROOT_SOURCES  The root sources of a scenario: every element that is the
%   target of NO physical relation. Rule edges (operator '<=' / '>=',
%   upr_type 'constraint_based') are not physical relations (SEMANTICS.md
%   §12.3), so a bound element fed only by a rule edge is a root.
%   A source_specific scoping entry must name a root source; any other name
%   makes the rule MALFORMED (OD2, eval_fix/od2/PREREG.md §1.3).
    syms = scenario.symbols(:)';
    is_target = false(size(syms));
    for r = 1:numel(scenario.relations)
        rel = scenario.relations(r);
        op = ''; if isfield(rel, 'operator') && ~isempty(rel.operator), op = rel.operator; end
        ut = ''; if isfield(rel, 'upr_type') && ~isempty(rel.upr_type), ut = rel.upr_type; end
        if any(strcmp(op, {'<=', '>='})) || strcmp(ut, 'constraint_based')
            continue;
        end
        is_target = is_target | strcmp(syms, rel.target_symbol);
    end
    roots = syms(~is_target);
end
