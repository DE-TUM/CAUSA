function [pred, found] = resolve_scoping_predicate(target_dim, S, source_id)
% RESOLVE_SCOPING_PREDICATE  Select the predicate for one propagation edge.
%
% Ordinary target predicates always match. A source_specific predicate
% matches only when source_id identifies one of its entries.

    if nargin < 3
        source_id = '';
    end
    if isstring(target_dim) && isscalar(target_dim)
        target_dim = char(target_dim);
    end
    if isstring(source_id) && isscalar(source_id)
        source_id = char(source_id);
    end

    pred = [];
    found = false;
    if ~isstruct(S) || ~isfield(S, 'rules') || ~isstruct(S.rules) ...
            || ~ischar(target_dim) || ~isfield(S.rules, target_dim)
        return;
    end

    candidate = S.rules.(target_dim);
    if ~isstruct(candidate) || ~isfield(candidate, 'type')
        return;
    end
    if ~strcmp(candidate.type, 'source_specific')
        pred = candidate;
        found = true;
        return;
    end

    if ~ischar(source_id) || isempty(source_id) ...
            || ~isfield(candidate, 'entries')
        return;
    end
    idx = find(strcmp({candidate.entries.source}, source_id), 1, 'first');
    if ~isempty(idx)
        pred = candidate.entries(idx).predicate;
        found = true;
    end
end
