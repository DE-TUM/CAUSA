function checkColumnMap(op, G_old, ids_old, G_new, ids_new, M, fresh)
%MMSCORE.ADAPT.CHECKCOLUMNMAP  Content invariant for factor identity.
%
%   checkColumnMap(OP, G_OLD, IDS_OLD, G_NEW, IDS_NEW, M, FRESH)
%
%   Counting labels catches a missing one. It does NOT catch a permutation, or
%   a drop plus an add of the same count -- and `andSelective` does exactly
%   that: it appends slack columns and then deletes zero columns, so the net
%   count can coincide while the mapping is wrong. This checks CONTENT.
%
%   For every id present in both IDS_OLD and IDS_NEW, the column it labels must
%   satisfy the operation's own transform:
%
%       G_NEW(:, j) == M * G_OLD(:, i)      where ids_new(j) == ids_old(i)
%
%   M is the affine map for an image step, and the identity for an
%   intersection (an intersection must leave the original columns untouched and
%   only append). FRESH lists ids that are allowed to be new in IDS_NEW -- slack
%   columns from an intersection, or the single remainder column from
%   inflateRemainder. Any other new id is a re-mint and is an error.
%
%   Off unless MMSCORE_ID_DEBUG=1, because it is O(columns) matrix work on every
%   operation. The full v2 run is expected to pass it at 1e-12.

    if ~strcmp(getenv('MMSCORE_ID_DEBUG'), '1'), return; end
    if nargin < 6 || isempty(M), M = []; end
    if nargin < 7, fresh = []; end

    TOL = 1e-12;
    ids_old = ids_old(:)'; ids_new = ids_new(:)';

    if numel(ids_new) ~= size(G_new, 2)
        error('mmscore:columnMap:Width', ...
            ['%s: %d ids for %d columns. The id vector labels the columns of ' ...
             'G and must have one entry each.'], op, numel(ids_new), size(G_new, 2));
    end

    if numel(unique(ids_new)) ~= numel(ids_new)
        d = unique(ids_new(hist_dup(ids_new)));
        error('mmscore:columnMap:Duplicate', ...
            '%s: id(s) %s label more than one column.', op, mat2str(d));
    end

    % (1) no id may appear that was neither carried over nor declared fresh
    appeared = setdiff(ids_new, ids_old);
    unexplained = setdiff(appeared, fresh(:)');
    if ~isempty(unexplained)
        error('mmscore:columnMap:ReMint', ...
            ['%s: id(s) %s appear in the result but were neither carried from ' ...
             'the operand nor declared as freshly minted. That is a re-mint, ' ...
             'and it silently breaks factor sharing across models.'], ...
            op, mat2str(unexplained));
    end

    % (2) every carried id's column must satisfy the transform
    [common, i_old, i_new] = intersect(ids_old, ids_new, 'stable');
    for k = 1:numel(common)
        col_old = G_old(:, i_old(k));
        col_new = G_new(:, i_new(k));
        if isempty(M)
            expect = col_old;
        else
            expect = M * col_old;
        end
        if numel(expect) ~= numel(col_new)
            error('mmscore:columnMap:Dim', ...
                '%s: id %g maps a %d-row column onto %d rows.', ...
                op, common(k), numel(expect), numel(col_new));
        end
        err = max(abs(col_new - expect));
        if ~(err <= TOL)
            error('mmscore:columnMap:Content', ...
                ['%s: id %g carries the wrong column. max|G_new - M*G_old| = ' ...
                 '%.3g, tolerance %.1g. A permutation or a drop-plus-add of ' ...
                 'the same count would look correct to a count check and is ' ...
                 'exactly what this catches.'], op, common(k), err, TOL);
        end
    end
end

function m = hist_dup(v)
    m = false(size(v));
    [s, ord] = sort(v);
    d = [false, diff(s) == 0];
    m(ord(d)) = true;
end
