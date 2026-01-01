function expr = resolve_element_ids(expr, symbols, id_pairs)
%RESOLVE_ELEMENT_IDS  Rewrite element ids in an expression into symbols.
%   expr = RESOLVE_ELEMENT_IDS(expr, symbols, id_pairs)
%   Corpus expressions are written in element-id space, e.g. CP_PLOSS1
%   'e25 = -80*e24 + 0.06*e6 + 75.2'. id_pairs is an N x 2 cell {id, symbol}
%   over every element of the scenario (scenario.element_index_by_id). A token
%   that is a scenario symbol stays as it is; a token that is an element id is
%   replaced by that element's symbol. A token that is both a symbol and the id
%   of an element with a different symbol is ambiguous and raises
%   mmscore:expr:ambiguousId. (v21 label post-pass, LABELS_PREREG.md §1: the
%   remainder code did not resolve ids, so 354 affine relations carried an
%   undefined remainder.)
    if nargin < 3 || isempty(id_pairs) || isempty(expr)
        return;
    end
    ids = id_pairs(:, 1); syms = id_pairs(:, 2);
    toks = unique(regexp(expr, '(?<![0-9.\w])([a-zA-Z_]\w*)', 'match'));
    for i = 1:numel(toks)
        t = toks{i};
        k = find(strcmp(ids, t), 1);
        if isempty(k), continue; end
        if any(strcmp(symbols, t))
            if ~strcmp(syms{k}, t)
                error('mmscore:expr:ambiguousId', ...
                    'token "%s" is a symbol and the id of element "%s" in: %s', t, syms{k}, expr);
            end
            continue;
        end
        expr = regexprep(expr, ['(?<![\w.])' t '(?!\w)'], syms{k});
    end
end
