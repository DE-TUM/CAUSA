function [npass, nfail] = test_gate_exact_magnitude()
%TEST_GATE_EXACT_MAGNITUDE  The gate must expose the LP-exact arriving quantity.
%
%   The scoping gate compares norm(F*G_src) -- the 2-norm of the WHOLE
%   [source, target] block, with no reference to the source's own constraint
%   set. Two consequences, both measured in GATE_LP_GAP.md and both asserted
%   here:
%
%     * the value is dominated by rows that are not the target. On a
%       constraint_based spec-bound edge the target row of F*G is identically
%       zero, so NOTHING arrives at the certified part, yet the gate reads the
%       bounded quantity's own generators.
%     * it is constraint-blind, so it cannot tell a source that delivers
%       0.596 from one that delivers nothing.
%
%   GROUND TRUTH is not taken from the code under test:
%     - wind_turbine/N_min <- N_fatigue is `constraint_based`. Its F has an
%       identically zero target row, so the arriving half-width is 0 by
%       construction, for any source set. The naive norm is the bounded
%       quantity's own generator mass (~2e6 on v1).
%     - deltaiot/SNR_m4_gw is the only certified part reached by a `parametric`
%       edge. Its two sources deliver 0.596491 and 0 (a phantom: L1 says 0.596,
%       the constraint set says nothing). The naive norm is 14.7837 for BOTH,
%       i.e. it cannot separate them. deltaiot is identical on v1 and v2.
%       causa-rp-0.19 (stale corpus, not stale code): the v2.1 rebuild left one
%       edge into SNR_m4_gw (from h), so (d)-(g) read the v2 DeltaIoT scenario,
%       copied byte-for-byte from source commit 1af4491 into
%       tests/unit/fixtures/deltaiot_mms_v2.json. Pinned values unchanged.
%       Naive values cross-validated 30/30 against production
%       block_reason.g_norm (GATE_LP_GAP.md).
%
%   (a) check_allowed returns the magnitude beside the verdict.
%   (b) the magnitude carries BOTH readings, and they differ.
%   (c) wind/N_min: exact == 0 while naive is large.
%   (d) deltaiot: exact separates 0.596491 from 0; naive reports 14.7837 twice.
%   (e) the magnitude is recorded on EVERY edge, not only blocked ones.

    npass = 0; nfail = 0;
    TOL = 1e-6;
    fprintf('==================== TEST: gate exact magnitude ====================\n');

    % ---- (a) two-output check_allowed ----------------------------------
    try
        S = scoping_rule({}, Inf, struct('t', norm_threshold(1.0)));
        [allowed, mag] = check_allowed('t', S, [0.5 0.3], 'src');
        ok = islogical(allowed) && ~isempty(mag);
        [npass,nfail] = tally(ok, npass, nfail, '(a) check_allowed returns a magnitude beside the verdict');
    catch e
        [npass,nfail] = tally(false, npass, nfail, ...
            sprintf('(a) check_allowed 2-output (ABSENT: %s)', e.message));
    end

    % ---- (b) magnitude carries both readings ---------------------------
    try
        S = scoping_rule({}, Inf, struct('t', norm_threshold(1.0)));
        Gr  = [2 0.8; 0 0];                       % target row 2 is zero
        ctx = struct('A', [1 1], 'b', 0, 'row', 2);
        [~, mag] = check_allowed('t', S, Gr, 'src', ctx);
        ok = isstruct(mag) && isfield(mag,'naive') && isfield(mag,'exact') ...
             && abs(mag.naive - norm(Gr)) <= TOL ...
             && abs(mag.exact - 0) <= TOL;       % row 2 is zero -> nothing arrives
        [npass,nfail] = tally(ok, npass, nfail, ...
            '(b) magnitude reports naive and exact, and they differ on a zero target row');
    catch e
        [npass,nfail] = tally(false, npass, nfail, ...
            sprintf('(b) magnitude struct (ABSENT: %s)', e.message));
    end

    % ---- (c)/(d)/(e) live, on the corpus -------------------------------
    % (c) SEMANTICS.md §7.2: the spec-bound pass-through must FIRE on a
    %     constraint_based edge. Before it, the target row of F*G is the
    %     identity row and r_e was 0 for any source set; after it, r_e is the
    %     bounded quantity's own arriving extent. Assert the substitution
    %     happened and that the naive reading is still the whole-block norm.
    try
        M = scope_magnitudes_for('wind_turbine');
        k = 'N_fatigue->N_min';
        if isKey(M, k)
            m = M(k);
            pt = isfield(m,'passthrough') && m.passthrough;
            % EXACT value, derived by hand from the corpus before running.
            % SEMANTICS.md §7.2: once the spec-bound pass-through fires, the
            % retained magnitude on a constraint_based edge is the bounded
            % quantity's OWN arriving extent. N_fatigue is a declared root with
            % interval [0.9623899116516114, 1.4392270698547363], so that extent
            % is the half-width (hi - lo)/2 = 0.2384185791015624, which is the
            % generator the corpus declares for it (0.2384185791015625; they
            % differ only in the last bit, from the JSON round-trip).
            % ~isnan(m.exact) alone would pass on any finite number at all.
            N_FATIGUE_HALFWIDTH = 0.2384185791015625;
            okC = pt && (m.naive > 1e3) && ~isnan(m.exact) ...
                  && abs(m.exact - N_FATIGUE_HALFWIDTH) <= 1e-12;
            [npass,nfail] = tally(okC, npass, nfail, sprintf( ...
                '(c) wind/N_min: spec-bound pass-through fired (exact %.6g, naive %.4g)', ...
                m.exact, m.naive));
        else
            [npass,nfail] = tally(false, npass, nfail, '(c) wind/N_min edge not found');
        end
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(c) wind/N_min (ERROR: %s)', e.message));
    end

    % (f) SEMANTICS.md §7.3: r_e over several incoming edges is the MAX, not
    %     the latest. deltaiot/SNR_m4_gw is the recorded consequence -- its
    %     latest incoming edge delivers 0.0104647583872 while the other delivers
    %     0.596491, so the two conventions differ by 57x.
    %
    %     RE-PINNED. This assertion used to require the latest edge to be
    %     EXACTLY 0 -- "the phantom". That 0 was an artefact of the old
    %     writeback, which appended a coupling row on dimensions the target
    %     model does not own and thereby pinned the source's accumulated state
    %     to a point; an edge out of a point delivers nothing. Extent coupling
    %     removed the collapse and the edge now has its true magnitude.
    %     Producing commit: d620932 (measured), merged as 6f44cb4.
    %     Old expected 0. New expected 0.0104647583872.
    %
    %     The MAX-not-latest rule is unaffected and keeps its own justification:
    %     a bound on a retained magnitude is a worst case, and the latest edge
    %     is emission order, which is relation order in the JSON. Reordering two
    %     relations must not move a verdict.
    LATEST_EDGE = 0.0104647583872;
    try
        res = run_domain('deltaiot');
        [r, info] = retained_extent(res, 'SNR_m4_gw');
        okF = abs(r - 0.596491) <= 1e-4 && info.n_edges >= 2 ...
              && abs(info.latest - LATEST_EDGE) <= 1e-9;
        [npass,nfail] = tally(okF, npass, nfail, sprintf( ...
            '(f) deltaiot r_e = max = %.6g over %d edges; latest-edge would give %.6g', ...
            r, info.n_edges, info.latest));
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(f) retained_extent (ERROR: %s)', e.message));
    end

    % (g) a parametric edge must NOT get the pass-through -- it carries a real
    %     cross term, so the substitution must not fire.
    try
        M = scope_magnitudes_for('deltaiot');
        k = 'SNR_m2_m4->SNR_m4_gw';
        m = M(k);
        okG = ~(isfield(m,'passthrough') && m.passthrough);
        [npass,nfail] = tally(okG, npass, nfail, ...
            '(g) pass-through does NOT fire on a parametric edge');
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(g) parametric edge (ERROR: %s)', e.message));
    end

    try
        M = scope_magnitudes_for('deltaiot');
        k1 = 'SNR_m2_m4->SNR_m4_gw';
        k2 = 'SNR_m6_m4->SNR_m4_gw';
        if isKey(M, k1) && isKey(M, k2)
            m1 = M(k1); m2 = M(k2);
            % m2 (SNR_m6_m4) RE-PINNED from 0 to 0.0104647583872 for the reason
            % in (f): the 0 was the old writeback's point-collapse, not a
            % property of the edge. Producing commit d620932, merged 6f44cb4.
            okD = abs(m1.exact - 0.596491) <= 1e-4 ...
               && abs(m2.exact - 0.0104647583872) <= 1e-9 ...
               && abs(m1.naive - 14.7837)  <= 1e-3 ...
               && abs(m2.naive - 14.7837)  <= 1e-3;
            [npass,nfail] = tally(okD, npass, nfail, sprintf( ...
                '(d) deltaiot: exact %.6g vs %.6g separated; naive %.5g reported twice', ...
                m1.exact, m2.exact, m1.naive));
        else
            [npass,nfail] = tally(false, npass, nfail, '(d) deltaiot edges not found');
        end

        % (e) both deltaiot edges are ADMITTED under the empty rule, so a
        %     magnitude on them proves recording is not confined to blocks.
        okE = isKey(M, k1) && isKey(M, k2) && ~M(k1).blocked && ~M(k2).blocked;
        [npass,nfail] = tally(okE, npass, nfail, ...
            '(e) magnitude recorded on ADMITTED edges, not only blocked ones');
    catch e
        [npass,nfail] = tally(false, npass, nfail, sprintf('(d) deltaiot (ERROR: %s)', e.message));
        [npass,nfail] = tally(false, npass, nfail, '(e) magnitude on admitted edges');
    end

    fprintf('---- gate exact magnitude: %d passed, %d failed ----\n', npass, nfail);
end


function res = run_domain(domain_name)
    doms = mmscore.io.corpus();
    d = doms(strcmp({doms.name}, domain_name));
    res = mmscore.prop.runScenario(scenario_json(d), d.scenario_id, make_run_opts(d));
end


function M = scope_magnitudes_for(domain_name)
%SCOPE_MAGNITUDES_FOR  Run one domain with the empty rule and collect the
%   magnitude the gate recorded on each edge into a certified part.
    M = containers.Map();
    doms = mmscore.io.corpus();
    d = doms(strcmp({doms.name}, domain_name));
    json = scenario_json(d);
    res = mmscore.prop.runScenario(json, d.scenario_id, make_run_opts(d));
    for k = 1:numel(res.graph.edges)
        e = res.graph.edges{k};
        if ~any(strcmp(d.certified_parts, e.target_id)), continue; end
        if ~isfield(e, 'scope_magnitude') || isempty(e.scope_magnitude)
            error('edge %s->%s carries no scope_magnitude', e.source_id, e.target_id);
        end
        m = e.scope_magnitude;
        m.blocked = e.blocked;
        M([e.source_id '->' e.target_id]) = m;
    end
end


function j = scenario_json(d)
%SCENARIO_JSON  The corpus scenario of D; deltaiot reads the v2 fixture (two edges into SNR_m4_gw, see header).
    if strcmp(d.name, 'deltaiot')
        j = fullfile(causa_root(), 'tests', 'unit', 'fixtures', 'deltaiot_mms_v2.json');
    else
        j = fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', d.json_file);
    end
end


function [np,nf] = tally(ok, np, nf, name)
    if ok, np = np+1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf+1; fprintf('   [FAIL] %s\n', name); end
end
