function [npass, nfail] = test_source_specific()
%TEST_SOURCE_SPECIFIC  Phase-1 acceptance: source-specific scoping rules.
%
%   (a) a source-specific rule BLOCKS the matching source->target propagation;
%   (b) it does NOT block a DIFFERENT source into the same target;
%   (c) a scenario with NO source-specific entries reproduces the current
%       3-arg check_allowed results bit-identically (regression guard — must
%       already pass before the port).
%
%   Written test-first: before the port, (a)/(b) must FAIL because the
%   capability is absent (source_specific undefined and/or check_allowed is
%   3-arg and rejects the 4th source_id argument); (c) must already PASS.
    npass = 0; nfail = 0;
    fprintf('==================== TEST: source-specific rules ====================\n');

    % ---- (a) matching source is blocked ----
    % rule on target g_bridge: from w_pad demand uncertainty-free (block any
    % nonzero incoming), from d_disc allow up to a large norm.
    try
        rules = struct();
        rules.g_bridge = source_specific('w_pad', uncertainty_free(), ...
                                         'd_disc', norm_threshold(1e6));
        S = scoping_rule({}, Inf, rules);
        G = [0.5 0.3];                                  % nonzero incoming row
        a_match = check_allowed('g_bridge', S, G, 'w_pad');
        okA = (a_match == false);                       % uncertainty_free + nonzero -> BLOCK
        [npass,nfail] = tally(okA, npass, nfail, '(a) matching source w_pad->g_bridge is blocked');
    catch e
        fprintf('   (a) capability absent: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, '(a) matching source w_pad->g_bridge is blocked');
    end

    % ---- (b) different source into same target is NOT blocked ----
    try
        rules = struct();
        rules.g_bridge = source_specific('w_pad', uncertainty_free(), ...
                                         'd_disc', norm_threshold(1e6));
        S = scoping_rule({}, Inf, rules);
        G = [0.5 0.3];                                  % norm ~0.583 < 1e6
        a_other = check_allowed('g_bridge', S, G, 'd_disc');
        okB = (a_other == true);                        % norm_threshold(1e6) satisfied -> ALLOW
        [npass,nfail] = tally(okB, npass, nfail, '(b) other source d_disc->g_bridge is allowed');
    catch e
        fprintf('   (b) capability absent: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, '(b) other source d_disc->g_bridge is allowed');
    end

    % ---- (c) regression guard: 3-arg legacy path unchanged (passes NOW) ----
    try
        % E_free gate
        S1 = scoping_rule({'X'});
        c1 = (check_allowed('X', S1, [1 0]) == false);       % X protected -> block
        c2 = (check_allowed('Y', S1, [1 0]) == true);        % Y free -> allow
        % epsilon gate
        S2 = scoping_rule({}, 0.1);
        c3 = (check_allowed('Z', S2, [1 0]) == false);       % norm 1 > 0.1 -> block
        c4 = (check_allowed('Z', S2, [0.05 0]) == true);     % norm 0.05 <= 0.1 -> allow
        % ordinary (non-source-specific) predicate, 3-arg
        r = struct(); r.T = norm_threshold(0.05);
        S3 = scoping_rule({}, Inf, r);
        c5 = (check_allowed('T', S3, [0.5 0]) == false);     % norm 0.5 > 0.05 -> block
        c6 = (check_allowed('T', S3, [0.01 0]) == true);     % norm 0.01 <= 0.05 -> allow
        okC = c1 && c2 && c3 && c4 && c5 && c6;
        [npass,nfail] = tally(okC, npass, nfail, '(c) legacy 3-arg path bit-identical (regression guard)');
    catch e
        fprintf('   (c) ERROR: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, '(c) legacy 3-arg path bit-identical (regression guard)');
    end

    fprintf('---- source-specific: %d passed, %d failed ----\n', npass, nfail);
end

function [np,nf] = tally(ok, np, nf, name)
    if ok, np = np+1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf+1; fprintf('   [FAIL] %s\n', name); end
end
