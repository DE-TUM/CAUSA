function Z = cz_empty_marker(n)
%CZ_EMPTY_MARKER  An explicit EMPTY constrained zonotope in R^n (OD2b C6a, B3).
%
%   One zero generator and the row 1*xi = 2, which no xi in [-1, 1] satisfies.
%   Measured on CORA v2025.2.0 (tests/test_cora_pinned.m): representsa(Z,
%   'emptySet') is TRUE for it, and it survives reduce('girard'), compact_
%   ('zeros'), affineMap and and_ with a conZonotope or a halfspace unchanged.
%   The first form of this marker, 0*xi = 1, was NOT a reliable carrier:
%   representsa read it as non-empty and reduce / compact_ stripped it to a
%   0-column row that reads as a point. CORA's interval() reads BOTH forms as
%   [0, 0], so no reader may take emptiness from the geometry: the edge label
%   (trace event z_ref_status, read through zref_usable) is authoritative.
%   It replaces the original marker conZonotope(zeros(n,1), zeros(n,0)), a
%   POINT AT THE ORIGIN that every reader saw as "pinned at 0".
    Z = conZonotope(zeros(n, 1), zeros(n, 1), 1, 2);
end
