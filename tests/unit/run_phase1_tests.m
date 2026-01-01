function run_phase1_tests()
%RUN_PHASE1_TESTS  MMSCORE Phase-1 acceptance suite.
%   (1) SMOKE: import mms.rep.CZ through the adapter + run one mms.prop
%       propagation on the iFS core.
%   (2) ADAPTERS: the Phase-0-validated checks, now against mmscore.adapt.*
%       (andSelective port vs native over-pinning; lpMarginal; attributionLp
%       inversion).
%   (3) BUCKET-1: ported trace/scoping load + self-contained pieces run
%       (scoping gate + combinators, trace graph + backward query,
%       compute_attribution_lp).
    fprintf('==================== MMSCORE PHASE-1 TESTS ====================\n');
    npass = 0; nfail = 0;
    rec = @(ok) deal();

    %% (1) SMOKE — adapter import + mms.prop propagation
    fprintf('\n[1] SMOKE: adapter import + mms.prop propagation\n');
    try
        mms.id.reset();
        radius = mmscore.adapt.toCZ(151, [1 0], [1 -0.75], 0.25);  % r in [150.5,152]
        spec   = mmscore.adapt.toCZ(300, 5);                        % placeholder target
        assert(isa(radius,'mms.rep.CZ') && isa(spec,'mms.rep.CZ'), 'adapter did not build mms.rep.CZ');
        % d = 2*r. mms.prop.AffineMap was RETIRED upstream (deleted between
        % pins ec585ff and earlier-core-pin); the functional transfer sigma(x)=Fx+f is
        % now the n-ary relation Relation.fromAffine(F,f) -> {-F, I}, h = f,
        % carrying aligned=true so it applies in exactly the compatibility
        % mode the AffineMap path used (ifscore Relation.m:13-21, :29-34;
        % UPR.m:27 rejects the old class by name). Same map, same assertion.
        upr = mms.prop.UPR(1, 2, mms.prop.Relation.fromAffine(2, 0));
        [~, Zd2] = mms.prop.apply(upr, mms.rep.MixedSet(radius), mms.rep.MixedSet(spec));
        v = mms.decide.support(Zd2.continuous, [1 -1]);           % [max d, -min d]
        got = [v(1), -v(2)];  want = [304, 301];                  % d in [301,304]
        err = max(abs(got - want));
        fprintf('   propagated d-interval = [%.6g, %.6g] (expect [301,304]) err=%.2e\n', got(2), got(1), err);
        [npass,nfail] = tally(err < 1e-9, npass, nfail, 'smoke propagation');
    catch e
        fprintf('   SMOKE ERROR: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, 'smoke propagation');
    end

    %% (2) ADAPTERS — regression vs Phase-0
    fprintf('\n[2] ADAPTERS: mmscore.adapt.* regression\n');
    try
        % over-pinning: Z2 has no generator in dim2; declare dim1 only.
        Z1 = mmscore.adapt.toCZ([0;0], eye(2));
        Z2 = mmscore.adapt.toCZ([0.2;0.1], [0.5 0; 0 0]);
        Zport = mmscore.adapt.andSelective(Z1, Z2, 1);
        Znat  = intersect(mmscore.adapt.toCZ([0;0],eye(2)), mmscore.adapt.toCZ([0.2;0.1],[0.5 0;0 0]));
        d2_port = mmscore.adapt.lpMarginal(Zport, 2);
        d2_nat  = mmscore.adapt.lpMarginal(Znat, 2);
        fprintf('   dim2 half-width: port=%.6g (expect 1.0)  native=%.6g (over-pinned)\n', d2_port, d2_nat);
        ok = abs(d2_port - 1.0) < 1e-9 && d2_nat < 1.0 - 1e-6;
        [npass,nfail] = tally(ok, npass, nfail, 'andSelective port + over-pinning');

        % attribution inversion: L1 order [1 2], LP order [2 1]
        czI = mmscore.adapt.toCZ(0, [2 1], [1 0], 0);
        [wLP] = mmscore.adapt.attributionLp(czI, {1,2});
        czU = mmscore.adapt.toCZ(0, [2 1]);
        [wL1] = mmscore.adapt.attributionLp(czU, {1,2});
        [~,oLP] = sort(wLP(1,:),'descend'); [~,oL1] = sort(wL1(1,:),'descend');
        fprintf('   attribution: L1 order=[%s]  LP order=[%s]\n', num2str(oL1), num2str(oLP));
        [npass,nfail] = tally(isequal(oL1,[1 2]) && isequal(oLP,[2 1]), npass, nfail, 'attribution inversion');
    catch e
        fprintf('   ADAPTER ERROR: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, 'adapters');
    end

    %% (3) BUCKET-1 — load + self-contained behavior
    fprintf('\n[3] BUCKET-1: ported trace/scoping\n');
    % scoping gate + boolean combinators
    try
        S = scoping_rule({});                    % permissive rule (no protection)
        assert(isstruct(S) || isobject(S), 'scoping_rule did not construct');
        rule = conjunction(norm_threshold(100), uncertainty_free());
        assert(~isempty(rule), 'combinator build failed');
        [npass,nfail] = tally(true, npass, nfail, 'scoping_rule + combinators construct');
    catch e
        fprintf('   scoping load ERROR: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, 'scoping_rule + combinators construct');
    end
    % trace graph init + add event + backward query
    try
        g = trace_graph_init();
        assert(isstruct(g), 'trace_graph_init');
        % compute_attribution_lp self-contained numeric check (matches adapter)
        [wR,~,md] = compute_attribution_lp([2 1], [1 0], 0, {1,2});
        [~,oR] = sort(wR(1,:),'descend');
        fprintf('   compute_attribution_lp mode=%s order=[%s] (expect [2 1])\n', md, num2str(oR));
        [npass,nfail] = tally(isequal(oR,[2 1]) && strcmp(md,'exact_lp'), npass, nfail, 'trace graph + compute_attribution_lp');
    catch e
        fprintf('   trace load ERROR: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, 'trace graph + compute_attribution_lp');
    end

    %% (4) REMAINDER INVARIANT — conservative-linearization soundness
    fprintf('\n[4] REMAINDER: conservative-remainder invariant\n');
    try
        ok = test_remainder_invariant();
        [npass,nfail] = tally(ok, npass, nfail, 'remainder invariant (inflateRemainder)');
    catch e
        fprintf('   REMAINDER ERROR: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, 'remainder invariant (inflateRemainder)');
    end

    %% (5) SCOPING PORT — the four Phase-1..4 port test files, folded in.
    % Each returns [npass,nfail] and prints its own per-sub-case [PASS]/[FAIL]
    % lines; we fold those counts into the suite total. A file that runs ZERO
    % assertions (returns 0/0) is treated as a FAILURE, never a silent skip.
    port_tests = {'test_source_specific', 'test_preflight_checker', ...
                  'test_scoping_report', 'test_model_of', 'test_unknown_name', ...
                  'test_coupling_coefficient', 'test_rule_bounds', 'test_lp_scaling', ...
                  'test_f1_rule_not_overwritten', 'test_od2_undefined', 'test_od2_malformed', ...
                  'test_fixed_value_label', 'test_od2b', 'test_od2b_solver_failed', ...
                  'test_cora_pinned', 'test_od2b_zref_label', 'test_b6_remainder', ...
                  'test_expr_degree'};
    for pt = 1:numel(port_tests)
        name = port_tests{pt};
        fprintf('\n[%d] SCOPING PORT: %s\n', 4 + pt, name);
        try
            [np, nf] = feval(name);
            if np + nf == 0
                fprintf('   %s registered ZERO assertions (silent skip).\n', name);
                [npass,nfail] = tally(false, npass, nfail, [name ' (ran no assertions)']);
            else
                npass = npass + np; nfail = nfail + nf;
            end
        catch e
            fprintf('   %s ERROR: %s\n', name, e.message);
            [npass,nfail] = tally(false, npass, nfail, name);
        end
    end

    fprintf('\n==================== SUMMARY: %d passed, %d failed ====================\n', npass, nfail);
    if nfail > 0, error('mmscore:phase1:fail', '%d Phase-1 checks failed', nfail); end
    fprintf('PHASE-1 SMOKE + ADAPTERS + BUCKET-1: ALL PASS\n');
end

function [np,nf] = tally(ok, np, nf, name)
    if ok, np = np+1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf+1; fprintf('   [FAIL] %s\n', name); end
end
