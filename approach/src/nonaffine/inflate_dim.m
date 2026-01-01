function Z_out = inflate_dim(Z, dim, r)
%INFLATE_DIM  Minkowski-add a segment of half-width R along dimension DIM.
%   Realises the conservative-linearization remainder as one extra generator.
%
%   NON-AFFINE MODULE. The remainder generator only exists for conservatively
%   linearized non-affine relations; exact affine maps never inflate. See
%   nonaffine/README.md.
    if ~isfinite(r) || r <= 0
        Z_out = Z;
        return;
    end
    n = size(Z.c, 1);
    gvec = zeros(n, 1);
    gvec(dim) = r;
    Z_out = Z + zonotope(zeros(n, 1), gvec);
end
