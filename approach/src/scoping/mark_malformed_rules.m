function S = mark_malformed_rules(S, scenario)
%MARK_MALFORMED_RULES  Flag every source_specific rule of S that names a
%   non-root (OD2, eval_fix/od2/PREREG.md §1.3): pred.malformed = true and
%   pred.malformed_entries = the offending names with their kind. check_allowed
%   then returns allowed = false, status 'malformed' for its target, instead
%   of falling through to allowed = true when no entry matches the edge.
    if ~isstruct(S) || ~isfield(S, 'rules') || ~isstruct(S.rules), return; end
    f = fieldnames(S.rules);
    for i = 1:numel(f)
        p = S.rules.(f{i});
        if ~isstruct(p) || ~isfield(p, 'type') || ~strcmp(p.type, 'source_specific'), continue; end
        K = source_entry_kinds(p, scenario);
        bad = K(~strcmp({K.kind}, 'root'));
        p.malformed = ~isempty(bad);
        p.malformed_entries = bad;
        S.rules.(f{i}) = p;
    end
end
