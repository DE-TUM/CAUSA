function [npass, nfail] = test_od2_undefined()
%TEST_OD2_UNDEFINED  OD2: an undefined reading makes the rule undefined; it is
%   never a pass, never a violation, never a conflict, never a number
%   (eval_fix/od2/PREREG.md §1.2, §1.4, §1.5 F2/F3/F4). Hand-written cases.
%   (1) evaluate_rule: disjunction / conjunction / negation at an undefined
%       magnitude -> tf false, status 'undefined_magnitude' (not Kleene: the
%       disjunction with a satisfiable child is still undefined).
%   (2) check_allowed with S.exact_magnitude and an EMPTY source set xi1 = 2
%       (exact magnitude NaN; amendment O1): allowed false, status 'undefined_magnitude' -- not the
%       naive norm (norm([0.1 0]) = 0.1 <= 1 would have ADMITTED it).
%   (3) classify_gate (check_scoping_consistency's categoriser): undefined ->
%       'undefined', blocked-and-defined -> 'conflict', allowed -> 'allowed'.
%   (4) compute_predicate_enforcement: an element whose r_e is NaN is reported
%       in UNDEFINED, not in VIOLATED.
%   (5) delivered_extent of a name that is not a scenario symbol -> NaN.

    npass = 0; nfail = 0;
    fprintf('============ TEST: OD2 undefined ============\n');

    % (1)
    p_or  = disjunction(norm_threshold(1), uncertainty_free());
    p_and = conjunction(norm_threshold(1), norm_threshold(2));
    p_not = negation(uncertainty_free());
    [t1, s1] = evaluate_rule(p_or,  [], NaN);
    [t2, s2] = evaluate_rule(p_and, [], NaN);
    [t3, s3] = evaluate_rule(p_not, [], NaN);
    ok1 = ~t1 && ~t2 && ~t3 && all(strcmp({s1, s2, s3}, 'undefined_magnitude'));
    [npass, nfail] = check(ok1, sprintf('(1) or/and/not at NaN -> undefined (%s, %s, %s)', s1, s2, s3), npass, nfail);

    % (2) empty source set: 0*xi = 1
    S = scoping_rule({}, Inf, struct('t', norm_threshold(1.0)));
    S.exact_magnitude = true;
    ctx = struct('A', [1 0], 'b', 2, 'row', 1);     % xi1 = 2: outside the box, empty (amendment O1)
    [allowed, mag, st] = check_allowed('t', S, [0.1 0], 'src', ctx);
    ok2 = ~allowed && strcmp(st, 'undefined_magnitude') && isnan(mag.exact);
    [npass, nfail] = check(ok2, sprintf('(2) exact NaN -> allowed=%d status=%s (no norm fallback)', allowed, st), npass, nfail);

    % (3)
    c = {classify_gate(false, 'undefined_magnitude'), classify_gate(false, 'malformed'), ...
         classify_gate(false, 'ok'), classify_gate(true, 'ok')};
    ok3 = isequal(c, {'undefined', 'undefined', 'conflict', 'allowed'});
    [npass, nfail] = check(ok3, sprintf('(3) classify_gate -> {%s}', strjoin(c, ', ')), npass, nfail);

    % (4) element 'nosuch' is not a symbol: delivered_extent gives NaN
    fx = fullfile(causa_root(), 'subjects', 'fixtures', 'data', 'lp_tiny_contribution.json');
    res = mmscore.prop.runScenario(fx, 'fixture_lp_tiny_contribution', ...
        struct('verbose', false, 'stop_on_error', true, 'scoping_rule', scoping_rule({})));
    S4 = scoping_rule({}, Inf, struct('nosuch', norm_threshold(1)));
    [viol, ~, undef] = compute_predicate_enforcement(res, S4);
    ok4 = isempty(viol) && isequal(undef, {'nosuch'});
    [npass, nfail] = check(ok4, sprintf('(4) NaN r_e -> undefined {%s}, violated {%s}', ...
        strjoin(undef, ','), strjoin(viol, ',')), npass, nfail);

    % (5)
    r5 = delivered_extent(res, 'nosuch');
    [npass, nfail] = check(isnan(r5), sprintf('(5) delivered_extent(not a symbol) = %g (expect NaN)', r5), npass, nfail);

    fprintf('--- test_od2_undefined: %d passed, %d failed ---\n', npass, nfail);
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s\n', msg); end
end
