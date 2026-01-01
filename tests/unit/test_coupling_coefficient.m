function [npass, nfail] = test_coupling_coefficient()
%TEST_COUPLING_COEFFICIENT  Structural relations read affine_coeff; an
%   underivable coupling coefficient is undefined, never 1.0.
%
%   Fixture (hand-written, values hand-derived). Symbols x, y, z with centres
%   2, 5, 7. Id-space expressions use ids e1, e2 that are not symbols, as the
%   v2 corpus does.
%     (1) structural, affine_coeff = 0.75, id-space expression
%         -> F(y,x) = 0.75, alpha_source declared_affine_coeff  (was 1.0)
%     (2) structural, NO affine_coeff, id-space expression 'e2 = 1*e1'
%         -> mmscore:dispatch:undefinedCoefficient, reason names e1 (was 1.0)
%     (3) parametric, NO affine_coeff, 'y = 3*z' with source x (absent)
%         -> undefined, reason "d(target)/d(x) is 0"                (was 1.0)
%     (4) parametric, NO affine_coeff, 'y = 2.5*x' -> Jacobian 2.5 (defined)
%     (5) compute_coupling_alpha itself: NaN + method 'undefined' for (2)

    npass = 0; nfail = 0;
    fprintf('============ TEST: coupling coefficient, no unit fallback ============\n');
    syms = {'x', 'y', 'z'};
    Z = struct('c', [2; 5; 7]);

    base = struct('id', 'T', 'upr_type', 'structural', 'operator', 'affine', ...
                  'source_symbol', 'x', 'target_symbol', 'y', ...
                  'expression', 'e2 = 1*e1', 'affine_coeff', []);

    % (1)
    r1 = base; r1.affine_coeff = 0.75;
    [~, F, ~, nt] = build_relation_dispatch(r1, Z, Z, syms);
    [npass, nfail] = check(F(2,1) == 0.75 && strcmp(nt.alpha_source, 'declared_affine_coeff') ...
        && ~nt.alpha_is_nominal, sprintf('(1) structural reads affine_coeff: F(y,x) = %.17g, %s', ...
        F(2,1), nt.alpha_source), npass, nfail);

    % (2)
    [id, msg] = dispatch_error(base, Z, syms);
    [npass, nfail] = check(strcmp(id, 'mmscore:dispatch:undefinedCoefficient') && contains(msg, 'e1'), ...
        sprintf('(2) structural, no coefficient: %s | %s', id, msg), npass, nfail);

    % (3)
    r3 = base; r3.upr_type = 'parametric'; r3.expression = 'y = 3*z';
    [id, msg] = dispatch_error(r3, Z, syms);
    [npass, nfail] = check(strcmp(id, 'mmscore:dispatch:undefinedCoefficient') && contains(msg, 'd(target)/d(x) is 0'), ...
        sprintf('(3) source absent: %s | %s', id, msg), npass, nfail);

    % (4)
    r4 = base; r4.upr_type = 'parametric'; r4.expression = 'y = 2.5*x';
    [~, F4, ~, nt4] = build_relation_dispatch(r4, Z, Z, syms);
    [npass, nfail] = check(abs(F4(2,1) - 2.5) <= 1e-9 * 2.5 && strcmp(nt4.alpha_source, 'jacobian'), ...
        sprintf('(4) derivable: F(y,x) = %.17g (%s)', F4(2,1), nt4.alpha_source), npass, nfail);

    % (5)
    [a5, i5] = compute_coupling_alpha(base, Z.c, syms, 1, 2);
    [npass, nfail] = check(isnan(a5) && strcmp(i5.method, 'undefined') && ~isempty(i5.reason), ...
        sprintf('(5) compute_coupling_alpha: alpha = %g, method %s, reason "%s"', a5, i5.method, i5.reason), ...
        npass, nfail);

    fprintf('  coupling-coefficient fixture: %d passed, %d failed\n', npass, nfail);
end

function [id, msg] = dispatch_error(rel, Z, syms)
    id = ''; msg = '';
    try
        build_relation_dispatch(rel, Z, Z, syms);
    catch ME
        id = ME.identifier; msg = ME.message;
    end
end

function [np, nf] = check(ok, msg, np, nf)
    if ok
        fprintf('  [PASS] %s\n', msg); np = np + 1;
    else
        fprintf('  [FAIL] %s\n', msg); nf = nf + 1;
    end
end
