function [st, cert] = cz_feasibility(A, b, C, d, e)
%CZ_FEASIBILITY  Three-valued emptiness decision for { xi : A xi = b, C xi <= d, |xi| <= 1 }
%   (OD2b amendment B3, user condition 1).
%
%   [st, cert] = cz_feasibility(A, b)          equalities only
%   [st, cert] = cz_feasibility(A, b, C, d)    plus inequalities
%   [st, cert] = cz_feasibility(A, b, C, d, e) inequalities C xi <= d - e, with
%                the offset e kept SEPARATE so the exact check uses d and e as
%                given (d - e is never rounded; e.g. d = a bound, e = h'c)
%
%   st = 'feasible'    an LP point xi in the box satisfies every row within the
%                      pipeline's comparison tolerance (1e-9, relative to the
%                      row's scale). cert.xi is that point.
%   st = 'infeasible'  ONLY with a Farkas certificate (y free, lambda >= 0) with
%                          y'b - lambda'(d - e)  >  || A'y - C'lambda ||_1
%                      VERIFIED EXACTLY in decimal arithmetic on the original
%                      (unscaled) data (java.math.BigDecimal: every double is
%                      exact, products and sums are exact). For any xi in the box
%                      with A xi = b and C xi <= d, y'A xi - lambda'C xi >=
%                      y'b - lambda'd would be <= the 1-norm, a contradiction.
%                      cert.y, cert.lambda, cert.margin (lhs - rhs, as a double).
%   st = 'undecided'   neither: no verified point, no verified certificate. It
%                      is NEVER read as empty (caller labels it 'and_failed').
%
%   A solver status alone never decides emptiness: an infeasible exitflag with
%   no exactly verified certificate is 'undecided' (the P-A1 failure mode).
    if nargin < 3 || size(C, 1) == 0, C = zeros(0, size(A, 2)); d = zeros(0, 1); end % OD2b B4: rows, not isempty
    if nargin < 5 || isempty(e), e = zeros(size(d)); end
    e = e(:);
    if size(A, 1) == 0, A = zeros(0, size(C, 2)); b = zeros(0, 1); end % OD2b B4: rows, not isempty: an m x 0 block keeps its rows
    b = b(:); d = d(:);
    p = max(size(A, 2), size(C, 2));
    if size(A, 2) ~= p, A = [A, zeros(size(A, 1), p - size(A, 2))]; end
    if size(C, 2) ~= p, C = [C, zeros(size(C, 1), p - size(C, 2))]; end
    m = size(A, 1); q = size(C, 1);
    cert = struct('xi', [], 'y', [], 'lambda', [], 'margin', NaN, 'how', '');
    st = 'undecided';
    if m == 0 && q == 0, st = 'feasible'; cert.xi = zeros(p, 1); cert.how = 'no rows'; return; end

    % ---- 1) single-row certificates: 0 = b_i ~= 0, or 0 <= d_k < 0 ----
    for i = 1:m
        if all(A(i, :) == 0) && b(i) ~= 0
            y = zeros(m, 1); y(i) = sign(b(i));
            if verify(A, b, C, d, e, y, zeros(q, 1))
                st = 'infeasible'; cert.y = y; cert.lambda = zeros(q, 1); cert.how = 'zero row';
                cert.margin = abs(b(i)); return;
            end
        end
    end
    for k = 1:q
        if all(C(k, :) == 0) && d(k) - e(k) < 0
            la = zeros(q, 1); la(k) = 1;
            if verify(A, b, C, d, e, zeros(m, 1), la)
                st = 'infeasible'; cert.y = zeros(m, 1); cert.lambda = la; cert.how = 'zero row';
                cert.margin = e(k) - d(k); return;
            end
        end
    end
    if p == 0, st = 'feasible'; cert.xi = zeros(0, 1); cert.how = 'no columns'; return; end

    % ---- row scaling (same set; eval_fix/lp_scaling/PREREG.md) ----
    sA = max(abs([A, b]), [], 2); sA(sA == 0) = 1;
    dd = d - e;                                   % rounded: for the LP only, never for the verdict
    sC = max(abs([C, dd]), [], 2); sC(sC == 0) = 1;
    As = A ./ sA; bs = b ./ sA; Cs = C ./ sC; ds = dd ./ sC;
    o = optimoptions('linprog', 'Display', 'none', 'Algorithm', 'dual-simplex');

    % ---- 2) primal: a point in the box ----
    pr_flag = NaN;
    try
        [xi, ~, pr_flag] = linprog(zeros(p, 1), cz(Cs), cz(ds), cz(As), cz(bs), -ones(p, 1), ones(p, 1), o);
        if pr_flag == 1 && ~isempty(xi)
            xi = min(max(xi, -1), 1);
            tolA = 1e-9 * max([ones(m, 1), abs(b), sum(abs(A), 2)], [], 2);
            tolC = 1e-9 * max([ones(q, 1), abs(d), abs(e), sum(abs(C), 2)], [], 2);
            if all(abs(A * xi - b) <= tolA) && all(C * xi + e - d <= tolC)
                st = 'feasible'; cert.xi = xi; cert.how = 'lp point'; return;
            end
        end
    catch
    end

    % ---- 3) dual: a Farkas certificate, verified exactly ----
    % variables z = [y (m); lambda (q); t (p)]:  min sum t
    %   A'y - C'lambda - t <= 0,  -A'y + C'lambda - t <= 0,  b'y - d'lambda = 1
    try
        I = eye(p);
        Ain = [As', -Cs', -I; -As', Cs', -I];
        bin = zeros(2 * p, 1);
        Aeq = [bs', -ds', zeros(1, p)];
        lb = [-inf(m, 1); zeros(q, 1); zeros(p, 1)];
        f = [zeros(m + q, 1); ones(p, 1)];
        [z, fval, flag] = linprog(f, Ain, bin, Aeq, 1, lb, [], o);
        if flag == 1 && fval < 1
            y = z(1:m) ./ sA; la = max(z(m + 1:m + q), 0) ./ sC;   % back to the original rows
            [ok, margin] = verify(A, b, C, d, e, y, la);
            if ok
                st = 'infeasible'; cert.y = y; cert.lambda = la; cert.margin = margin;
                cert.how = 'farkas'; return;
            end
        end
    catch
    end
    cert.how = sprintf('undecided (primal flag %g)', pr_flag);
end

function M = cz(M)
% linprog wants [] rather than 0-row matrices
    if isempty(M), M = []; end
end

function [ok, margin] = verify(A, b, C, d, e, y, la)
%VERIFY  Exact check of y'b - la'(d - e) > ||A'y - C'la||_1 with la >= 0.
    ok = false; margin = NaN;
    if any(la < 0) || any(~isfinite([y; la])), return; end
    BD = @(x) java.math.BigDecimal(x);
    lhs = BD(0);
    for i = 1:numel(y), if y(i) ~= 0, lhs = lhs.add(BD(y(i)).multiply(BD(b(i)))); end, end
    for k = 1:numel(la)
        if la(k) ~= 0
            lhs = lhs.subtract(BD(la(k)).multiply(BD(d(k))));
            lhs = lhs.add(BD(la(k)).multiply(BD(e(k))));
        end
    end
    rhs = BD(0);
    for j = 1:size(A, 2)
        s = BD(0);
        for i = 1:numel(y), if y(i) ~= 0 && A(i, j) ~= 0, s = s.add(BD(y(i)).multiply(BD(A(i, j)))); end, end
        for k = 1:numel(la), if la(k) ~= 0 && C(k, j) ~= 0, s = s.subtract(BD(la(k)).multiply(BD(C(k, j)))); end, end
        rhs = rhs.add(s.abs());
    end
    ok = lhs.compareTo(rhs) > 0;
    margin = lhs.subtract(rhs).doubleValue();
end
