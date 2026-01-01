function Zc = inflateRemainder(cz, dim, r)
%MMSCORE.ADAPT.INFLATEREMAINDER  iFS-core port of SEAMS inflate_dim.
%
%   Zc = mmscore.adapt.inflateRemainder(cz, dim, r)
%
%   Minkowski-add the conservative-linearization remainder as ONE extra
%   generator r*e_dim (appended LAST, unconstrained), on the iFS mms.rep.CZ
%   representation:  Z_out = Z + { r*e_dim * xi : |xi|<=1 }.
%
%   Matches inflate_dim exactly: r not finite or r <= 0 is a NO-OP (exact
%   affine relations add no column); r > 0 adds a generator that carries mass
%   r on `dim` and ZERO on every other dimension (the remainder inflates only
%   the target dimension — it never touches off-target freedom).
    if ~isfinite(r) || r <= 0
        Zc = cz;
        return;
    end
    n = cz.n;
    g = zeros(n, 1); g(dim) = r;
    G = [cz.G, g];
    A = cz.A; % OD2b B4: rows, not isempty: an m x 0 block keeps its rows (zero coefficients)
    if size(A, 1) == 0, A = zeros(0, size(cz.G, 2)); elseif size(A, 2) == 0, A = zeros(size(A, 1), size(cz.G, 2)); end
    A = [A, zeros(size(A, 1), 1)];       % new generator is unconstrained
    % The remainder column is a genuinely NEW factor -- the linearisation error,
    % which no other model shares -- so it takes a fresh id. The carried
    % columns keep theirs, unchanged: inflation is a Minkowski sum, not a map.
    ids_in = [];
    try, ids_in = cz.ids(:)'; catch, end
    if numel(ids_in) ~= size(cz.G, 2)
        ids_in = mmscore.adapt.freshIds(size(cz.G, 2));
    end
    ids_out = [ids_in, mmscore.adapt.freshIds(1)];
    Zc = mmscore.adapt.toCZ(cz.c, G, A, cz.b, ids_out);
    mmscore.adapt.checkColumnMap('inflateRemainder', cz.G, ids_in, G, ids_out, ...
                                [], ids_out(end));
end
