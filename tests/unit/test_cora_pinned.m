function [npass, nfail] = test_cora_pinned()
%TEST_CORA_PINNED  CORA behaviour the OD2b workaround depends on (amendment B3,
%   user condition 4). Each case asserts an OBSERVATION measured on CORA
%   v2025.2.0. A failure here does not mean MMSCORE is wrong: it means CORA
%   changed, and B3 (cz_empty_marker, splitHalf, isEmptyCompat, zref_usable)
%   must be re-examined before relying on it.
%   (1) representsa(conZonotope(0,0,0,1),'emptySet') is FALSE  (the all-zero
%       row 0*xi = 1 is not seen; the first marker form)
%   (2) interval(conZonotope(0,0,0,1)) is [0, 0]
%   (3) reduce(...,'girard') strips 0*xi = 1 to a 0-column row
%   (4) and_([9,11], {x <= 5}) returns a non-empty set at x = 9: the slack
%       construction with coefficient 0.5*(lb-ub) and lb = 9 > ub = 5 yields
%       the face {x = lb}, outside the halfspace
%   (5) the marker 1*xi = 2 (cz_empty_marker): representsa TRUE, and still
%       TRUE after reduce, compact_, affineMap, and_ with a conZonotope and
%       with a halfspace
%   (6) interval(cz_empty_marker(1)) is [0, 0] -- interval cannot see either
%       marker, which is why no reader may decide emptiness from geometry
%   (7) (amendment B4) the marker after F*M + f and after the constructor copy
%       is still seen empty by representsa, and EVERY operation's output in
%       (5) and (7) is 'infeasible' with an exactly verified certificate under
%       cz_feasibility (the LP that decides the label)

    npass = 0; nfail = 0;
    fprintf('============ TEST: CORA pinned behaviour (%s) ============\n', CORAVERSION);
    M0 = conZonotope(0, 0, 0, 1);
    [npass, nfail] = check(~representsa(M0, 'emptySet'), '(1) representsa(0*xi=1) is false', npass, nfail);
    I = interval(M0);
    [npass, nfail] = check(infimum(I) == 0 && supremum(I) == 0, sprintf('(2) interval(0*xi=1) = [%g, %g]', infimum(I), supremum(I)), npass, nfail);
    R = reduce(conZonotope(zeros(2,1), zeros(2,1), 0, 1), 'girard', 200);
    [npass, nfail] = check(size(R.G, 2) == 0 && isequal(size(R.A), [1 0]) && R.b == 1, ...
        sprintf('(3) reduce strips 0*xi=1: G %s, A %s, b %g', mat2str(size(R.G)), mat2str(size(R.A)), R.b), npass, nfail);
    Y = and_(conZonotope(10, 1), polytope(1, 5));
    IY = interval(Y);
    [npass, nfail] = check(~representsa(Y, 'emptySet') && abs(infimum(IY) - 9) < 1e-9 && abs(supremum(IY) - 9) < 1e-9, ...
        sprintf('(4) and_([9,11], x<=5) = [%.17g, %.17g], non-empty, outside the bound', infimum(IY), supremum(IY)), npass, nfail);
    M = cz_empty_marker(2);
    ops = {M, reduce(M, 'girard', 200), compact_(M, 'zeros', eps), CS_Types.affineMap_cPZ(M, eye(2), [0; 0]), ...
           and_(M, conZonotope([0; 0], eye(2))), and_(M, polytope([1 0], 5))};
    seen = cellfun(@(Z) representsa(Z, 'emptySet'), ops);
    [npass, nfail] = check(all(seen), sprintf('(5) marker 1*xi=2 seen empty after none/reduce/compact/affineMap/and_cz/and_hs: %s', mat2str(seen)), npass, nfail);
    I1 = interval(cz_empty_marker(1));
    [npass, nfail] = check(infimum(I1) == 0 && supremum(I1) == 0, sprintf('(6) interval(marker 1*xi=2) = [%g, %g]', infimum(I1), supremum(I1)), npass, nfail);
    % (7)
    ops7 = [ops, {[1 0; 0 2] * M + [1; 1], conZonotope(M.c, M.G, M.A, M.b)}];
    seen7 = cellfun(@(Z) representsa(Z, 'emptySet'), ops7(end-1:end));
    lp7 = cell(1, numel(ops7)); mg7 = NaN(1, numel(ops7));
    for i = 1:numel(ops7)
        [lp7{i}, ct] = cz_feasibility(ops7{i}.A, ops7{i}.b); mg7(i) = ct.margin;
    end
    ok7 = all(seen7) && all(strcmp(lp7, 'infeasible')) && all(mg7 > 0);
    [npass, nfail] = check(ok7, sprintf('(7) F*M+f, copy seen empty %s; LP verdicts over all 8 outputs: {%s}, margins > 0: %d', ...
        mat2str(seen7), strjoin(lp7, ','), all(mg7 > 0)), npass, nfail);
    fprintf('--- test_cora_pinned: %d passed, %d failed ---\n', npass, nfail);
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s  -- CORA behaviour changed: re-examine OD2b B3\n', msg); end
end
