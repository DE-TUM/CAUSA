function [npass, nfail] = test_unknown_name()
%TEST_UNKNOWN_NAME  An unknown name in an expression is an error, never 1.0.
%
%   Fixture (hand-written, values hand-derived):
%     symbols  P_useful, eta_motor, P_motor   centres 0, 0.9, 200
%     good     'P_useful = eta_motor * P_motor'   d/dP_motor = 0.9
%     bad      'P_useful = eta_moter * P_motor'   'eta_moter' is misspelled
%
%   Before 2026-09-30 prepare_expr_eval set 'eta_moter' to 1.0, so the bad
%   expression evaluated to alpha = 1.0 instead of failing. Now:
%     (1) the parser raises mmscore:expr:unknownName, naming exactly the
%         misspelled token;
%     (2) try_eval_jacobian returns alpha = NaN and that name; nothing is
%         evaluated;
%     (3) taylm_remainder returns r = NaN, reason 'unresolved_params: eta_moter';
%     (4) the correctly spelled expression still evaluates: alpha = 0.9;
%     (5) pi is pi: d/dx of x/(2*pi) = 1/(2*pi), not 1/2;
%     (6) only this one error is converted: unknown_names rethrows any other,
%         and both callers let a different parser error through.

    npass = 0; nfail = 0;
    fprintf('============ TEST: unknown name is an error ============\n');

    syms = {'P_useful', 'eta_motor', 'P_motor'};
    c    = [0; 0.9; 200];
    good = 'P_useful = eta_motor * P_motor';
    bad  = 'P_useful = eta_moter * P_motor';

    % (1) the parser raises, naming the token
    id = ''; names = {};
    try
        prepare_expr_eval(bad, syms, c);
    catch ME
        id = ME.identifier;
        if strcmp(id, 'mmscore:expr:unknownName'), names = unknown_names(ME); end
    end
    [npass, nfail] = check(strcmp(id, 'mmscore:expr:unknownName') && isequal(names, {'eta_moter'}), ...
        sprintf('(1) parser raises mmscore:expr:unknownName [%s], got id "%s"', strjoin(names, ','), id), ...
        npass, nfail);

    % (2) Jacobian: undefined, NaN, never evaluated with a substitute
    [alpha, unres] = try_eval_jacobian(bad, syms, c, 3, 'P_motor');
    [npass, nfail] = check(isnan(alpha) && isequal(unres, {'eta_moter'}), ...
        sprintf('(2) try_eval_jacobian -> NaN (got %.17g), names [%s]', alpha, strjoin(unres, ',')), ...
        npass, nfail);

    % (3) remainder: undefined, NaN + reason
    rel = struct('expression', bad);
    [r, rinfo] = taylm_remainder(rel, syms, c, [0; 0.05; 10]);
    [npass, nfail] = check(isnan(r) && strcmp(rinfo.reason, 'unresolved_params: eta_moter'), ...
        sprintf('(3) taylm_remainder -> r = %g, reason "%s"', r, rinfo.reason), npass, nfail);

    % (4) correctly spelled: evaluates, hand-derived alpha = eta_motor = 0.9
    a4 = try_eval_jacobian(good, syms, c, 3, 'P_motor');
    [npass, nfail] = check(abs(a4 - 0.9) <= 1e-9 * 0.9, ...
        sprintf('(4) good expression: alpha = %.17g (expect 0.9)', a4), npass, nfail);

    % (5) pi resolves to pi
    a5 = try_eval_jacobian('y = x/(2*pi)', {'y', 'x'}, [0; 3], 2, 'x');
    [npass, nfail] = check(abs(a5 - 1/(2*pi)) <= 1e-9 / (2*pi), ...
        sprintf('(5) d/dx x/(2*pi) = %.17g (expect %.17g; pi=1 would give 0.5)', a5, 1/(2*pi)), ...
        npass, nfail);

    % (6) any other error propagates through unknown_names ...
    other = '';
    try
        try
            error('mmscore:test:other', 'not an unknown name');
        catch ME0
            unknown_names(ME0);
        end
    catch ME
        other = ME.identifier;
    end
    [npass, nfail] = check(strcmp(other, 'mmscore:test:other'), ...
        sprintf('(6a) unknown_names rethrows another error unchanged (got "%s")', other), ...
        npass, nfail);

    % ... and out of the callers: a centre vector one short makes the parser
    % fail with an indexing error, which must NOT become r = NaN.
    other = ''; r6 = [];
    try
        r6 = taylm_remainder(struct('expression', good), syms, c(1:2), [0; 0.05; 10]);
    catch ME
        other = ME.identifier;
    end
    [npass, nfail] = check(isempty(r6) && ~isempty(other) && ~strcmp(other, 'mmscore:expr:unknownName'), ...
        sprintf('(6b) taylm_remainder propagates a parser error (got "%s")', other), npass, nfail);
    other = '';
    try
        try_eval_jacobian(good, syms, c(1:2), 3, 'P_motor');
    catch ME
        other = ME.identifier;
    end
    [npass, nfail] = check(~isempty(other) && ~strcmp(other, 'mmscore:expr:unknownName'), ...
        sprintf('(6c) try_eval_jacobian propagates a parser error (got "%s")', other), npass, nfail);

    fprintf('  unknown-name fixture: %d passed, %d failed\n', npass, nfail);
end

function [np, nf] = check(ok, msg, np, nf)
    if ok
        fprintf('  [PASS] %s\n', msg); np = np + 1;
    else
        fprintf('  [FAIL] %s\n', msg); nf = nf + 1;
    end
end
