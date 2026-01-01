function [npass, nfail] = test_two_pass_rules()
%TEST_TWO_PASS_RULES  Pass-2 rule evaluation over the delivered image.
%
%   Pass 1 tests one edge's image before propagation; pass 2 tests the compound
%   delivered image after the graph exists. The two are NOT ordered, and the
%   assertions below pin both directions on real corpus data:
%
%   (a) delivered_extent returns a non-zero r_e where the gate's per-edge
%       reading is source-insensitive. brake/c_max: the gate reads 5 (the
%       g_bridge band) while attribution delivers a non-zero image whose
%       per-source contributions are the values of record, d_disc_cold 1.20363
%       among them (RECONVERGENCE_FIX.md §8).
%   (b) per-source contributions are grouped by SOURCE, not per path:
%       d_disc_cold reaches c_max along two paths and must appear ONCE.
%   (c) a satisfiable predicate is NOT violated, so the runner does not block
%       everything it is given.
%   (d) an unsatisfiable predicate IS violated, the runner blocks it, and the
%       verify gate then holds.
%   (e) source_specific is evaluated per source against A_e(s), not against the
%       element total.

    npass = 0; nfail = 0;
    fprintf('==================== TEST: two-pass rule evaluation ====================\n');

    jp  = fullfile(causa_root(),'subjects','corpus','data','CPS-MMS-dataset','brake_caliper_clearance_mms.json');
    sid = 'brake_mms_01_karacing_caliper_clearance';
    ro  = struct('verbose',false,'stop_on_error',false, ...
                 'forward_symbol','d_disc','query_symbol','c_min');

    % ---- (a)/(b) the delivered image ----
    try
        res = mmscore.prop.runScenario(jp, sid, ro);
        [r_e, per, info] = delivered_extent(res, 'c_max');
        % EXACT identity, derived by hand from the semantics before running.
        % c_max is separable by structure (every v2 part is), and for a
        % separable element the delivered extent IS the sum of its per-source
        % contributions: r_e = sum_s a_e(s). That is the definition the
        % attribution rests on, so it is the thing worth pinning -- r_e > 0
        % passes for any positive number and would not notice a contribution
        % being double-counted or dropped.
        sum_a = sum([per.contribution]);
        okA = ~isnan(r_e) && r_e > 0 && info.n_sources >= 4 ...
              && abs(r_e - sum_a) <= 1e-9 * max(1, abs(r_e));
        [npass,nfail] = tally(okA, npass, nfail, sprintf( ...
            '(a) brake/c_max delivered r_e = %.6g over %d distinct source(s), mode %s', ...
            r_e, info.n_sources, info.mode));

        idx = find(strcmp({per.source}, 'd_disc_cold'), 1);
        okB = numel(idx) == 1 && ~isempty(idx) ...
              && sum(strcmp({per.source}, 'd_disc_cold')) == 1 ...
              && abs(per(idx).contribution - 1.20363) <= 1e-4 ...
              && per(idx).n_paths >= 2;
        if isempty(idx)
            [npass,nfail] = tally(false, npass, nfail, '(b) d_disc_cold not found');
        else
            [npass,nfail] = tally(okB, npass, nfail, sprintf( ...
                '(b) d_disc_cold grouped by source: ONE entry, A_e = %.6g over %d paths', ...
                per(idx).contribution, per(idx).n_paths));
        end
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(a) delivered_extent (ERROR: %s)', e.message));
        [npass,nfail] = tally(false, npass, nfail, '(b) grouping by source');
    end

    % ---- (c) a satisfiable predicate is not violated ----
    try
        res = mmscore.prop.runScenario(jp, sid, ro);
        [r_e] = delivered_extent(res, 'c_max');
        S_ok = scoping_rule({}, Inf, struct('c_max', norm_threshold(r_e * 10)));
        [v, ~] = compute_predicate_enforcement(res, S_ok);
        [npass,nfail] = tally(isempty(v), npass, nfail, sprintf( ...
            '(c) norm_threshold(%.4g) with r_e = %.4g is SATISFIED (not blocked)', r_e*10, r_e));
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(c) satisfiable (ERROR: %s)', e.message));
    end

    % ---- (d) an unsatisfiable predicate is violated, blocked, and verified ----
    try
        S_bad = scoping_rule({}, Inf, struct('c_max', uncertainty_free()));
        out = mmscore.eval.runTwoPass(jp, sid, S_bad, ro);
        okD = ismember('c_max', out.violated) && out.verify.holds;
        [npass,nfail] = tally(okD, npass, nfail, sprintf( ...
            '(d) uncertainty_free violated -> blocked -> verify gate holds (still_violated = %d)', ...
            numel(out.verify.still_violated)));
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(d) runTwoPass (ERROR: %s)', e.message));
    end

    % ---- (e) source_specific evaluated per source ----
    try
        res = mmscore.prop.runScenario(jp, sid, ro);
        [~, per] = delivered_extent(res, 'c_max');
        i1 = find(strcmp({per.source}, 'd_disc_cold'), 1);
        a1 = per(i1).contribution;                    % 1.20363
        % Demand less than d_disc_cold delivers -> violated for THAT source,
        % while a generous bound on another source stays satisfied.
        S_ss = scoping_rule({}, Inf, struct('c_max', ...
            source_specific('d_disc_cold', norm_threshold(a1/2), ...
                            'd_wear',      norm_threshold(1e6))));
        [v, det] = compute_predicate_enforcement(res, S_ss);
        okE = ismember('c_max', v) && contains(det(1).reason, 'd_disc_cold');
        [npass,nfail] = tally(okE, npass, nfail, sprintf( ...
            '(e) source_specific per source: %s', det(1).reason));
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(e) source_specific (ERROR: %s)', e.message));
    end

    fprintf('---- two-pass rules: %d passed, %d failed ----\n', npass, nfail);
end

function [np,nf] = tally(ok, np, nf, name)
    if ok, np = np+1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf+1; fprintf('   [FAIL] %s\n', name); end
end
