function Z = cz_normalize_cora(Z)
%CZ_NORMALIZE_CORA  A CORA conZonotope whose constraint block is (rows x
%   size(G,2)) -- OD2b amendment B4, user point 3.
%
%   Measured (CORA v2025.2.0): conZonotope(c, G) stores A as 0 x size(G,2), but
%   CS_Types' affineMap_cPZ / reduce chain can leave a ZERO-ROW A whose column
%   count differs from G's (the 0 x 18 next to a 2 x 1 G in the second after-run).
%   That is F36's shape; it was not reported only because of check order. The
%   normal form is restored here; an m x 0 block keeps its rows (zero
%   coefficients), any other mismatch raises mmscore:cz:shapeMismatch.
    if ~isa(Z, 'conZonotope'), return; end
    ng = size(Z.G, 2);
    if size(Z.A, 2) == ng && (size(Z.A, 1) > 0 || isequal(size(Z.A), [0 ng])), return; end
    if size(Z.A, 1) == 0
        Z = conZonotope(Z.c, Z.G);
    else
        [A, b] = cz_norm_Ab(Z.A, Z.b, ng);
        Z = conZonotope(Z.c, Z.G, A, b);
    end
end
