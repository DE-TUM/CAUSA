function u = wrap_uncertainty(Z, dim_labels)
% WRAP_UNCERTAINTY  Wraps a zonotope Z with named state dimension labels.
%
% Z must have fields:
%   Z.c  : center vector (n×1)
%   Z.G  : generator matrix (n×γ)
%
% dim_labels : cell array of strings, one per row of Z.c.
%              Defaults to {'d_1', ..., 'd_n'} if omitted.
%
% Works with plain structs (.c/.G) and with CORA conZonotope objects,
% since both expose .c and .G fields.

    u.Z = Z;
    if nargin < 2
        n = size(Z.c, 1);
        u.dim_labels = arrayfun(@(i) sprintf('d_%d', i), ...
                                1:n, 'UniformOutput', false);
    else
        u.dim_labels = dim_labels;
    end
end
