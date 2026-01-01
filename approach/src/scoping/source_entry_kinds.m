function K = source_entry_kinds(pred, scenario)
%SOURCE_ENTRY_KINDS  Classify every entry of a source_specific predicate:
%   'root' (a root source of the scenario), 'intermediate' (a scenario symbol
%   that is the target of a physical relation), or 'not_a_symbol'.
%   A rule with any entry that is not 'root' is MALFORMED (OD2).
%   K: struct array (source, kind), in entry order.
    K = struct('source', {}, 'kind', {});
    if ~isstruct(pred) || ~isfield(pred, 'entries'), return; end
    roots = root_sources(scenario);
    for i = 1:numel(pred.entries)
        s = pred.entries(i).source;
        if any(strcmp(roots, s))
            k = 'root';
        elseif any(strcmp(scenario.symbols, s))
            k = 'intermediate';
        else
            k = 'not_a_symbol';
        end
        K(end + 1) = struct('source', s, 'kind', k); %#ok<AGROW>
    end
end
