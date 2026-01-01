function [w, off, A, b, st, ncanc] = lp_substitute_free(w, off, A, b, free)
%LP_SUBSTITUTE_FREE  Eliminate the free (unbounded) variables of
%       min/max  w'v + off   s.t.   A v = b,   |v_j| <= 1 for j not free
%   through their own equations (eval_fix/lp_scaling/PREREG.md §1). Returns
%   the same problem over the box variables only.
%
%   Gauss-Jordan with a FIXED pivot order: free columns in ascending order;
%   for each, the first unused row (ascending) with a non-zero entry. A row
%   not used as a pivot keeps no free entry and stays as a constraint row --
%   a second equation of an unknown is a constraint, never dropped.
%
%   Floating-point cancellation (amendment A2): M(i) tracks the magnitude of
%   the terms row i is built from; an entry with |a| <= 8*eps*M(i) is taken
%   as exactly 0. A row whose entries are then all 0 is dropped when its
%   right-hand side passes the §3 rule against 0 at magnitude M(i)
%   (amendment A1), and makes the system EMPTY otherwise.
%
%   st: 'ok' | 'empty' | 'unbounded' (the objective depends on a free
%   variable that no equation determines). NCANC: the number of non-zero
%   entries (objective and rows) that A2 set to 0, logged per LP.
    w = w(:)'; b = b(:); free = logical(free(:)');
    st = 'ok'; ncanc = 0;
    m = size(A, 1);
    if m == 0, A = zeros(0, numel(w)); end
    M = zeros(m, 1);
    for i = 1:m, M(i) = max([abs(A(i, :)), abs(b(i))]); end
    Mw = max([abs(w), 0]);
    used = false(m, 1);
    for fc = find(free)
        piv = find(~used & A(:, fc) ~= 0, 1);
        if isempty(piv)
            if w(fc) ~= 0, st = 'unbounded'; return; end
            continue;
        end
        used(piv) = true;
        a = A(piv, fc);
        A(piv, :) = A(piv, :) / a; b(piv) = b(piv) / a; M(piv) = M(piv) / abs(a);
        A(piv, fc) = 1;
        for i = find(A(:, fc) ~= 0)'
            if i == piv, continue; end
            f = A(i, fc);
            A(i, :) = A(i, :) - f * A(piv, :); b(i) = b(i) - f * b(piv);
            A(i, fc) = 0;
            M(i) = max(M(i), abs(f) * M(piv));
        end
        if w(fc) ~= 0
            f = w(fc);
            off = off + f * b(piv);        % v_fc = b_piv - sum_{j ~= fc} A(piv,j) v_j
            w = w - f * A(piv, :); w(fc) = 0;
            Mw = max(Mw, abs(f) * M(piv));
        end
    end
    keep = ~used;
    A = A(keep, ~free); b = b(keep); M = M(keep);
    w = w(~free);
    z = w ~= 0 & abs(w) <= 8 * eps * Mw; ncanc = ncanc + nnz(z); w(z) = 0;
    drop = false(size(A, 1), 1);
    for i = 1:size(A, 1)
        z = A(i, :) ~= 0 & abs(A(i, :)) <= 8 * eps * M(i);
        ncanc = ncanc + nnz(z); A(i, z) = 0;
        if all(A(i, :) == 0)
            r = abs(b(i));
            if r <= 1e-9 * max(1, M(i)) && r <= 1e-6 * M(i) + 1e-15
                drop(i) = true;
            else
                st = 'empty'; return;
            end
        end
    end
    A(drop, :) = []; b(drop) = [];
end
