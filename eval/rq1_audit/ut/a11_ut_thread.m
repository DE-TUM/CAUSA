function a11_ut_thread(outDir, auditInput)
%A11_UT_THREAD  A11 steps 1-3 on the UncertainTree violating configuration (utree cps4), clearance
%   element `overlap`. No analysis code is changed; every value comes from the existing functions.
%   1. Audit: ra_audit(ra_load_arch(AUDITINPUT)) (from a11_audit_input.py); writes audit.csv
%      (ra_write_csv) and audit_groups.json (R.groups as returned).
%   2. Unfold: D_e of `overlap` from mmscore.state.compute; writes unfold_module.json (the oracle side
%      is a11_oracle.py).
%   3. Score: r_e = hw(D_e), rho_e = hw(B_e) if B_status is ok, a_e(s) (mmscore.state.attribution,
%      constraint-aware) and share = a_e(s) / sum_s a_e(s) (the workbench's Score table);
%      writes score.json.
%   Every file starts with (or carries) the mmscore.runProvenance line.
    R = mmscore.repoRoot();
    addpath(fullfile(R, 'audit'));   % CAUSA: approach/audit
    if ~exist(outDir, 'dir'), mkdir(outDir); end
    stamp = mmscore.runProvenance();
    % ---------------- 1. audit
    A = ra_load_arch(auditInput);
    RA = ra_audit(A);
    ra_write_csv(struct('run', 'a11', 'scenario', 'utree_cps4', 'R', RA), fullfile(outDir, 'audit.csv'));
    wr(fullfile(outDir, 'audit_groups.json'), jsonencode(struct('provenance', stamp, 'groups', RA.groups), 'PrettyPrint', true));
    % ---------------- 2./3. module
    file = fullfile(causa_root(), 'subjects', 'uncertaintree', 'utree_cps4DiscreteAndContinousUncertaintyTest_mms.json');
    raw = jsondecode(fileread(file)); if iscell(raw), raw = raw{1}; end
    sid = raw(1).scenario_id;
    S = mmscore.state.compute(load_mms_scenario(file, sid));
    st = mmscore.state.of(S, 'overlap');
    U = struct('provenance', stamp, 'element', 'overlap', 'D_status', st.D_status, ...
        'D_lo', num(st.D(1)), 'D_hi', num(st.D(2)), 'centre', num((st.D(1) + st.D(2)) / 2), ...
        'half_width', num(mmscore.state.hw(st, 'D')));
    wr(fullfile(outDir, 'unfold_module.json'), jsonencode(U, 'PrettyPrint', true));
    At = mmscore.state.attribution(S, 'overlap');
    tot = sum(At.a);
    src = struct('source', {}, 'a', {}, 'share', {});
    for j = 1:numel(At.sources)
        src(j) = struct('source', At.sources{j}, 'a', num(At.a(j)), 'share', num(At.a(j) / tot));
    end
    Sc = struct('provenance', stamp, 'element', 'overlap', 'r_e', num(mmscore.state.hw(st, 'D')), ...
        'B_status', st.B_status, 'reasons', {st.reasons}, 'a_lambda', num(At.a_lambda), 'sum_a', num(tot), 'sources', src);
    if strcmp(st.B_status, 'ok')
        Sc.B_lo = num(st.B(1)); Sc.B_hi = num(st.B(2)); Sc.rho_e = num(mmscore.state.hw(st, 'B'));
    else
        Sc.rho_e = 'undefined';
    end
    wr(fullfile(outDir, 'score.json'), jsonencode(Sc, 'PrettyPrint', true));
    fprintf('A11: audit %d rules; D = [%.17g, %.17g]; r_e %.17g; B_status %s\n', numel(RA.rules), st.D(1), st.D(2), mmscore.state.hw(st, 'D'), st.B_status);
end

function s = num(v)
    s = sprintf('%.17g', v);
end

function wr(fn, s)
    f = fopen(fn, 'w'); fprintf(f, '%s\n', s); fclose(f);
end
