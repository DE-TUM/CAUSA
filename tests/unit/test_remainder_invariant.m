function ok = test_remainder_invariant()
%TEST_REMAINDER_INVARIANT  Pin the conservative-remainder invariant so it can't
%   silently regress (same discipline as the native-intersect guard).
%
%   The remainder generator that makes a linearized non-affine relation SOUND
%   is r*e_tgt: it must (i) be PRESENT in the generator layout when r>0 and add
%   exactly one column; (ii) carry mass r on the TARGET dimension; (iii) carry
%   ZERO mass on every off-target dimension (it never touches off-target
%   freedom); (iv) be a NO-OP when r == 0 (exact-affine relations add no
%   column) or r is non-finite. Verified against mmscore.adapt.inflateRemainder,
%   which mmscore.prop.runScenario uses for every parametric/structural edge.
    ok = true;
    tol = 1e-12;
    cz = mmscore.adapt.toCZ([0.5; -1; 2], diag([1 3 0.5]));   % 3 gens, unconstrained
    nG0 = size(cz.G, 2);
    dim = 2; r = 0.15;

    z = mmscore.adapt.inflateRemainder(cz, dim, r);

    % (i) present: exactly one extra generator
    ok = check(ok, size(z.G,2) == nG0 + 1, 'r>0 adds exactly one generator');
    % (ii) mass r on the target dimension (support grows by r)
    m_tgt_before = mmscore.adapt.lpMarginal(cz, dim);
    m_tgt_after  = mmscore.adapt.lpMarginal(z,  dim);
    ok = check(ok, abs((m_tgt_after - m_tgt_before) - r) < tol, 'target half-width grows by exactly r');
    % (iii) ZERO mass on every off-target dimension
    for d = setdiff(1:cz.n, dim)
        db = mmscore.adapt.lpMarginal(cz, d);
        da = mmscore.adapt.lpMarginal(z,  d);
        ok = check(ok, abs(da - db) < tol, sprintf('off-target dim %d unchanged by remainder', d));
    end
    % (iii') the appended generator is exactly r*e_dim
    g = z.G(:, end); expect = zeros(cz.n,1); expect(dim) = r;
    ok = check(ok, max(abs(g - expect)) < tol, 'appended generator equals r*e_tgt');
    % (iv) no-op for r == 0 and non-finite r
    z0 = mmscore.adapt.inflateRemainder(cz, dim, 0);
    ok = check(ok, size(z0.G,2) == nG0, 'r==0 adds no generator (exact-affine)');
    zn = mmscore.adapt.inflateRemainder(cz, dim, NaN);
    ok = check(ok, size(zn.G,2) == nG0, 'r==NaN is a no-op');

    if ok, fprintf('  test_remainder_invariant: PASS\n'); else, fprintf('  test_remainder_invariant: FAIL\n'); end
end

function ok = check(ok, cond, msg)
    if cond, fprintf('   [PASS] %s\n', msg);
    else,    fprintf('   [FAIL] %s\n', msg); ok = false; end
end
