function [npass, nfail] = test_expr_degree()
%TEST_EXPR_DEGREE  LABELS_PREREG.md amendment 1: the symbolic affinity check.
%   (1) exact degrees of affine and non-affine forms, no numerical tolerance
%       (GG1's -2.9868e-14 term is degree 1)
%   (2) taylm_remainder with element ids resolved: GG1 / TDIST1 (whose CORA
%       taylm remainder was nonzero through coefficient pruning) give r = 0 by
%       'symbolic_affine'; a non-linear form still runs the Taylor model
%   (3) resolve_element_ids: ids -> symbols, symbols take precedence, an id that
%       is another element's symbol is an error
    npass = 0; nfail = 0;
    fprintf('============ TEST: symbolic affinity check ============\n');
    v = {'x', 'y', 'z'};
    cases = { ...
        '-2.9868e-14*x + 1.92606e-06*y + 2.02236e-07', 1; ...
        '1*x + 1*y + 1*z + 5.29396e-23', 1;  'x', 1;  '3', 0;  '2*pi', 0; ...
        '-(x - 2*y)/4 + 1e-300*z', 1;  'x .* 2 + y ./ 3', 1;  'x^1 + 2^-1*y', 1; ...
        'x*y', 2;  'x^2', 2;  'x/y', Inf;  'min(x, 15000)', Inf;  'sqrt(2)*x', 1; ...
        'max(x, y)', Inf;  'x^0.5', Inf;  '(x+1)^2 - x^2', 2;  'exp(y)', Inf;  'x^y', Inf};
    for i = 1:size(cases, 1)
        d = expr_degree(cases{i, 1}, v);
        [npass, nfail] = check(isequal(d, cases{i, 2}), sprintf('(1) degree(%s) = %g (expected %g)', cases{i, 1}, d, cases{i, 2}), npass, nfail);
    end
    syms = {'tau_gg', 'a_orb', 'dI', 'tau_aero', 'tau_srp', 'tau_dist'};
    P = {'e30', 'tau_gg'; 'e21', 'a_orb'; 'e20', 'dI'; 'e31', 'tau_aero'; 'e32', 'tau_srp'; 'e33', 'tau_dist'};
    c = [7e-8; 6771000; 0.1; 3e-7; 1e-8; 4e-7]; w = [1e-8; 1e5; 0.005; 5e-8; 1e-9; 1e-7];
    rels = {'e30 = -2.9868e-14*e21 + 1.92606e-06*e20 + 2.02236e-07', 'e33 = 1*e30 + 1*e31 + 1*e32 + 5.29396e-23'};
    for i = 1:numel(rels)
        [r, info] = taylm_remainder(struct('expression', rels{i}), syms, c, w, P);
        [npass, nfail] = check(r == 0 && strcmp(info.method, 'symbolic_affine'), ...
            sprintf('(2) %s: r = %g, method %s (expected exactly 0, symbolic_affine)', rels{i}, r, info.method), npass, nfail);
    end
    [r, info] = taylm_remainder(struct('expression', 'e30 = e21*e20'), syms, c, w, P);
    [npass, nfail] = check(r > 0 && strcmp(info.method, 'taylm'), ...
        sprintf('(2) e30 = e21*e20: r = %g > 0, method %s (Taylor model)', r, info.method), npass, nfail);
    e = resolve_element_ids('e30 = -2.9868e-14*e21 + 1e-3*dI', syms, P);
    [npass, nfail] = check(strcmp(e, 'tau_gg = -2.9868e-14*a_orb + 1e-3*dI'), sprintf('(3) resolved: %s', e), npass, nfail);
    try
        resolve_element_ids('x = e1 + 1', {'x', 'e1'}, {'e1', 'y'});
        ok = false;
    catch ME
        ok = strcmp(ME.identifier, 'mmscore:expr:ambiguousId');
    end
    [npass, nfail] = check(ok, '(3) an id that is another element''s symbol is an error', npass, nfail);
    fprintf('  %d passed, %d failed\n', npass, nfail);
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s\n', msg); end
end
