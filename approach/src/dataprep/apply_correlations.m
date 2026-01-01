function [Z, n_applied] = apply_correlations(Z, correlation_rows, col_ranges, uses_idx)
%APPLY_CORRELATIONS  Append declared correlation rows to an aggregated model.
%
%   [Z, n_applied] = APPLY_CORRELATIONS(Z, correlation_rows, col_ranges, uses_idx)
%
%   correlation_rows.A is expressed in GLOBAL generator-column coordinates --
%   the same coordinates col_ranges uses. An aggregated model holds only the
%   elements in uses_idx, concatenated in that order, so each row has to be
%   remapped into the model's own column layout before it can be appended.
%
%   A row is applied only when EVERY column it touches belongs to an element
%   the model actually carries. A correlation spanning two models is therefore
%   inert in each single-model aggregate and live in the trace model, which
%   carries all elements -- which is the correct reading: the coupling is a
%   statement about the joint set, and a model that holds only one of the two
%   sources cannot express it.
%
%   Returns Z unchanged, and n_applied = 0, when there are no rows. That path
%   allocates nothing and rebuilds nothing, so a scenario without declared
%   correlations produces a bit-identical set.
%
%   See also LOAD_MMS_SCENARIO, PARSE_CORRELATIONS.

    n_applied = 0;
    cz_assert_rows(correlation_rows.A, 'src/dataprep/apply_correlations.m:26');   % OD2b B4: unreached on v2, unfixed by design; loud if an m x 0 block arrives
    if isempty(correlation_rows) || ~isfield(correlation_rows, 'A') ...
            || isempty(correlation_rows.A)
        return;                       % inert: same object back
    end

    A_glob = correlation_rows.A;
    b_glob = correlation_rows.b;
    p_model = size(Z.G, 2);

    % ---- global column -> this model's column ----
    n_global = size(A_glob, 2);
    g2l = zeros(1, n_global);
    offset = 0;
    for q = 1:numel(uses_idx)
        e = uses_idx(q);
        cr = col_ranges{e};
        if cr(2) < cr(1)
            continue;                 % element contributes no generator column
        end
        width = cr(2) - cr(1) + 1;
        g2l(cr(1):cr(2)) = offset + (1:width);
        offset = offset + width;
    end

    if offset ~= p_model
        error('apply_correlations:LayoutMismatch', ...
            ['Model has %d generator columns but the element blocks in ' ...
             'uses_idx account for %d. The column layout assumed here ' ...
             '(blocks concatenated in uses_idx order) does not hold.'], ...
            p_model, offset);
    end

    keep = false(size(A_glob, 1), 1);
    A_loc = zeros(size(A_glob, 1), p_model);
    for r = 1:size(A_glob, 1)
        nz = find(A_glob(r, :) ~= 0);
        if isempty(nz)
            continue;                 % vacuous row: never append 0*xi = b
        end
        if any(g2l(nz) == 0)
            continue;                 % touches an element this model lacks
        end
        A_loc(r, g2l(nz)) = A_glob(r, nz);
        keep(r) = true;
    end

    if ~any(keep)
        return;
    end

    A_loc = A_loc(keep, :);
    b_loc = b_glob(keep);
    n_applied = size(A_loc, 1);

    A_new = Z.A;
    b_new = Z.b;
    if isempty(A_new)
        A_new = zeros(0, p_model);
        b_new = zeros(0, 1);
    end
    A_new = [A_new; A_loc];
    b_new = [b_new; b_loc(:)];

    Z = conZonotope(Z.c, Z.G, A_new, b_new);
end
