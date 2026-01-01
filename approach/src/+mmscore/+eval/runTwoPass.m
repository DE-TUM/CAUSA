function out = runTwoPass(json_path, scenario_id, S, opts)
%MMSCORE.EVAL.RUNTWOPASS  Two-pass rule evaluation: propagate, evaluate, block, verify.
%
%   out = mmscore.eval.runTwoPass(json_path, scenario_id, S, opts)
%
%   Pass 1 of the scoping gate tests ONE EDGE's image BEFORE propagation, which
%   makes enforcement sound by construction but means the quantity it tests is
%   post-writeback and source-insensitive (SEMANTICS.md §7.4), and that it never
%   sums several edges into the same element (SCOPING_RULES.md, no accumulation
%   check). This runner evaluates the SAME predicates against the COMPOUND
%   DELIVERED image instead, after the graph exists:
%
%     1. PROPAGATE  baseline run with no blocking, so the full graph is built.
%     2. EVALUATE   compute_predicate_enforcement over the delivered image
%                   (delivered_extent -> query_backward_weighted).
%     3. BLOCK      enforce_to_safety on the violated elements only.
%     4. VERIFY     re-propagate under that rule and RE-EVALUATE. The verify
%                   gate is what makes this sound without an a priori
%                   non-interference proof, exactly as method_targeted_repair
%                   Phase 3 argues.
%
%   Shape follows method_targeted (baseline -> derive -> re-run) with
%   method_targeted_repair's verify gate. Those three methods are NOT unified
%   here; that is worth doing and is deliberately out of scope.
%
%   SINGLE-SHOT BY DESIGN. Step 4 reports whether the re-propagated run still
%   violates anything; it does NOT iterate. See the LIMITATION note below.
%
%   LIMITATION — non-convergence is not handled, and iteration is not sound in
%   general on this corpus. Two independent reasons, neither addressed here:
%     * `negation` inverts the direction. Blocking removes inflow, so images
%       shrink; for uncertainty_free and norm_threshold that can only turn
%       violated -> satisfied. negation(norm_threshold(e)) is satisfied WHEN
%       r_e > e, so shrinking can turn satisfied -> violated and a fixpoint loop
%       can oscillate. Same asymmetry as the fail-safe inversion at
%       evaluate_rule.m:59.
%     * Shrinking one source can WIDEN another element. simple_repair's
%       solve_joint_shrink documents signed contributions explicitly --
%       "negative = shrinking root i grows part c through pooled-constraint
%       coupling" -- so monotonicity fails even without negation, through
%       andSelective's shared constraint rows.
%   A fixpoint therefore needs a termination guard and a stated policy. Neither
%   is built. If out.verify.still_violated is non-empty, that is a reportable
%   outcome, not something this function retries.
%
%   OUTPUT
%     out.baseline         pass-1 run (no blocking)
%     out.evaluated        detail from compute_predicate_enforcement
%     out.violated         elements violated on the baseline
%     out.S_enforced       the derived blocking rule
%     out.results          the re-propagated run
%     out.verify           struct(detail, still_violated, holds)
%     out.elapsed_sec

    if nargin < 4, opts = struct(); end
    tic_start = tic;

    run_opts = make_run_opts(opts);

    % ---- 1. PROPAGATE (no blocking) ----
    baseline = mmscore.prop.runScenario(json_path, scenario_id, run_opts);

    % ---- 2. EVALUATE over the delivered image ----
    [violated, detail] = compute_predicate_enforcement(baseline, S);

    % ---- 3. BLOCK only what is violated ----
    S_enf = enforce_to_safety(violated);
    % Carry the author's own flags forward; the derived rule is a pass-1
    % blocking gate on the violated elements, nothing more.
    if isfield(S, 'repair_enabled'),  S_enf.repair_enabled  = S.repair_enabled;  end
    if isfield(S, 'exact_magnitude'), S_enf.exact_magnitude = S.exact_magnitude; end

    enf_opts = run_opts;
    enf_opts.scoping_rule = S_enf;
    results = mmscore.prop.runScenario(json_path, scenario_id, enf_opts);

    % ---- 4. VERIFY: re-evaluate the ORIGINAL predicates on the new graph ----
    [still, vdetail] = compute_predicate_enforcement(results, S);

    out = struct();
    out.baseline    = baseline;
    out.evaluated   = detail;
    out.violated    = violated;
    out.S_enforced  = S_enf;
    out.results     = results;
    out.verify      = struct('detail', vdetail, 'still_violated', {still}, ...
                             'holds', isempty(still));
    out.elapsed_sec = toc(tic_start);
end
