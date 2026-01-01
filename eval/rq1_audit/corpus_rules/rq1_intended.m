function rq1_intended(outDir)
%RQ1_INTENDED  The intended RQ1 comparison: arriving uncertainty against the
%   ACTUAL RETAINED uncertainty, measured at the propagation event where the
%   retention happens.
%
%   THIS IS NOT THE 33/60 RESULT AND DOES NOT REPLACE IT. The existing RQ1
%   result in rq1_declared_rules.csv compares delivered_extent (an all-path
%   compound reconstructed from the declared roots) against retained_extent (a
%   MAXIMUM of per-edge magnitudes computed from each source's accumulated
%   state). Those are two architectural quantities over different variable
%   sets; neither is the element's actual state after retention. That result is
%   preserved unchanged, under its own names, and none of its counts are reused
%   here. See paper/icsa2027/RQ1_INTENDED.md.
%
%   THE QUANTITY MEASURED HERE. Propagation writes back to a target by
%   src/+mmscore/+adapt/andSelective.m, called at runScenario.m as
%
%       Z_safe = andSelective(Z_tgt_cz, Z_src_noc, declared_dims)
%
%   with Z1 = the target's own prior state and Z2 = the incoming image. The
%   adapter appends, for each declared dimension d, the coupling row
%
%       G1(d,:) xi_1 - G2(d,:) xi_2 = c2(d) - c1(d)
%
%   which is exactly the statement that the two sets agree on dimension d. So
%   at each writeback event there is a matched pair on the target's own
%   dimension:
%
%       D_e  the complete incoming candidate image, immediately BEFORE the
%            target's local admissibility restriction   (operand Z_src_noc)
%       L_e  the local admissible set                   (operand Z_tgt_cz)
%       B_e  the target's actual state, immediately AFTER that restriction
%            (the result Z_safe, constraint block included)
%
%   D_e against B_e is the intended comparison. It is the corpus analogue of
%   the paper's brake example, which stipulates B = D intersect L.
%
%   WHY THIS CANNOT BE READ OFF AN EXISTING TRACE. graph.writeback records
%   struct('c', Z_safe.c, 'G', Z_safe.G) -- the constraint block is dropped,
%   and neither operand is recorded at all. A half-width taken from c and G
%   alone is the unconstrained interval hull of Z_safe, whose dimension-d width
%   is L_e's, not B_e's: every coupling row lives in A and b. The pair must be
%   captured as it is formed, which is what the opt-in
%   record_writeback_pairs option added to runScenario does.
%
%   OBSERVATION POLICY (declared here, before any result is seen). An element
%   may be written back to more than once. Every event is exported. Rule-level
%   verdicts are reported under THREE fixed policies, all of them, always:
%
%       FIRST   the earliest writeback event on the element
%       LAST    the latest writeback event on the element  (the final state)
%       ALL     satisfied iff satisfied at every event
%
%   No policy is selected on the basis of what it yields, and no event is
%   selected for being the most or least favourable.
%
%   EMPTINESS IS NOT ZERO. Half-widths are computed by a 2-LP support pair that
%   reports an infeasible set as status 'infeasible' with a NaN magnitude.
%   phase0-gate/lp_marginal_support.m returns 0 for an empty set and is
%   deliberately NOT used here: an empty retained set is infeasibility, and a
%   rule must not be satisfied by it.
%
%   SOURCE-SPECIFIC RULES ARE NOT EVALUATED. D_e and B_e are magnitudes of the
%   element, aggregated over whatever the predecessor delivers. A
%   source_specific predicate binds a sub-predicate per declared ROOT source.
%   Applying an element-aggregate magnitude to it would answer a different
%   question, so those rules are reported as not_applicable_source_specific and
%   are excluded from every count with the denominator stated. (A writeback
%   event does carry one source symbol, but the image it delivers is that
%   predecessor's whole accumulated state, not the named root's contribution.)
%
%   Read-only with respect to attribution, gate, traversal and corpus JSONs.

    if nargin < 1
        outDir = fullfile(causa_root(), 'results', 'rq1_audit', 'rerun', 'corpus_rules');
    end
    startup();
    warning('off', 'all');

    SCR = fileparts(mfilename('fullpath'));
    v1  = getenv('MMSCORE_V1_DIR');
    if isempty(v1)
        v1 = fullfile(SCR, '..', '..', 'committed_corpus', 'CPS-MMS-dataset');
    end

    ev_csv   = fullfile(outDir, 'rq1_intended_events.csv');
    rule_csv = fullfile(outDir, 'rq1_intended_rules.csv');

    fe = fopen(ev_csv, 'w');
    fprintf(fe, ['corpus,domain,element,is_scoped,step,relation_id,source_symbol,' ...
                 'upr_type,mode,' ...
                 'D_hw,D_lo,D_hi,D_status,' ...
                 'Din_hw,Din_status,' ...
                 'L_hw,L_lo,L_hi,L_status,' ...
                 'B_hw,B_lo,B_hi,B_status,' ...
                 'ratio_B_over_D,B_within_D,B_within_L,B_eq_DcapL,max_endpoint_dev,' ...
                 'restriction_active,constraints_stripped_from_D\n']);

    fr = fopen(rule_csv, 'w');
    fprintf(fr, ['corpus,domain,rule_id,element,predicate,eps,n_events,policy,' ...
                 'D_hw,B_hw,arriving_verdict,retained_verdict,readings_agree,' ...
                 'D_status,B_status,evaluable,exclusion_reason\n']);

    R = rules_table_intended();
    acc = init_acc();

    sets = { {'v1_COMMITTED', v1}, ...
             {'v2_REBUILT', fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset')} };

    for si = 1:numel(sets)
        label = sets{si}{1};
        dataDir = sets{si}{2};
        if exist(dataDir, 'dir') ~= 7
            fprintf('  [%s] missing %s -- skipped\n', label, dataDir);
            continue;
        end
        doms = mmscore.io.corpus();
        for di = 1:numel(doms)
            dom = doms(di);
            json = fullfile(dataDir, dom.json_file);
            if exist(json, 'file') ~= 2, continue; end

            opts = make_run_opts(dom);
            opts.record_writeback_pairs = true;
            try
                res = mmscore.prop.runScenario(json, dom.scenario_id, opts);
            catch ME
                fprintf('  [%s/%s] run failed: %s\n', label, dom.name, ME.message);
                continue;
            end
            if ~isfield(res, 'writeback_pairs')
                fprintf('  [%s/%s] no writeback_pairs field -- instrumentation off?\n', ...
                        label, dom.name);
                continue;
            end

            ridx = find(strcmp({R.domain}, dom.name));
            scoped = unique({R(ridx).part});

            % ---- per-event measurement ----
            P = res.writeback_pairs;
            per_elem = struct('name', {}, 'rows', {});
            for k = 1:numel(P)
                row = measure_event(P{k});
                % OD2b C3: at an element downstream of an undecided writeback an
                % infeasible status is 'solver_failed', never counted as empty
                for fs = {'D_status', 'Din_status', 'L_status', 'B_status'}
                    row.(fs{1}) = undecided_relabel(res, row.element, row.(fs{1}));
                end
                is_scoped = any(strcmp(scoped, P{k}.target_symbol));
                emit_event(fe, label, dom.name, row, is_scoped);
                acc = tally_event(acc, row, is_scoped);
                j = find(strcmp({per_elem.name}, row.element), 1);
                if isempty(j)
                    per_elem(end+1) = struct('name', row.element, 'rows', {{row}}); %#ok<AGROW>
                else
                    per_elem(j).rows{end+1} = row;
                end
            end

            % ---- rule-level verdicts ----
            for ri = ridx(:)'
                acc = emit_rule(fr, label, R(ri), per_elem, acc);
            end
        end
    end

    fclose(fe);
    fclose(fr);
    report(acc, ev_csv, rule_csv);
end


% ===================== measurement =====================

function row = measure_event(p)
%MEASURE_EVENT  The matched pair on the element's own dimension.
    d = p.target_dim;
    row = struct();
    row.element     = p.target_symbol;
    row.step        = p.step;
    row.relation_id = p.relation_id;
    row.source      = p.source_symbol;
    row.upr_type    = p.upr_type;
    row.mode        = p.mode;

    [row.D_hw, row.D_lo, row.D_hi, row.D_status] = lp_dim_halfwidth(p.D_operand, d);
    [row.Din_hw, ~, ~, row.Din_status]           = lp_dim_halfwidth(p.D_incoming, d);
    [row.L_hw, row.L_lo, row.L_hi, row.L_status] = lp_dim_halfwidth(p.L, d);
    [row.B_hw, row.B_lo, row.B_hi, row.B_status] = lp_dim_halfwidth(p.B, d);

    % Was the incoming image's own constraint block discarded before the
    % restriction? (runScenario strips it at Z_src_noc.) Recorded, not assumed.
    cz_assert_rows(p.D_incoming.A, 'experiments/rq1_intended.m:196');   % OD2b B4: unreached on v2, unfixed by design; loud if an m x 0 block arrives
    row.stripped = size(p.D_incoming.A, 1) > 0;

    % Containment and the intersection identity, on this dimension only.
    tol = 1e-9 * max(1, max(abs([row.D_lo, row.D_hi, row.L_lo, row.L_hi])));
    row.within_D = tri(ok4(row.B_status, row.D_status) && ...
                       row.B_lo >= row.D_lo - tol && row.B_hi <= row.D_hi + tol);
    row.within_L = tri(ok4(row.B_status, row.L_status) && ...
                       row.B_lo >= row.L_lo - tol && row.B_hi <= row.L_hi + tol);
    % OD2 F28: a non-ok LP status leaves containment undefined (NaN), not 0
    if ~ok4(row.B_status, row.D_status), row.within_D = NaN; end
    if ~ok4(row.B_status, row.L_status), row.within_L = NaN; end
    if ok4(row.B_status, row.D_status) && strcmp(row.L_status, 'ok')
        clo = max(row.D_lo, row.L_lo);
        chi = min(row.D_hi, row.L_hi);
        row.dev = max(abs(row.B_lo - clo), abs(row.B_hi - chi));
        row.eq_cap = tri(chi >= clo - tol && row.dev <= tol);
    else
        row.dev = NaN;
        row.eq_cap = -1;
    end

    % The restriction is ACTIVE when it actually removed something on this
    % dimension, i.e. B is strictly narrower than the candidate image.
    if ok4(row.B_status, row.D_status)
        row.active = tri(row.B_hw < row.D_hw - tol);
        row.ratio = row.B_hw / row.D_hw;
        if row.D_hw == 0, row.ratio = NaN; end
    else
        row.active = -1;
        row.ratio = NaN;
    end
end


% ===================== rule evaluation =====================

function acc = emit_rule(fr, label, r, per_elem, acc)
    j = find(strcmp({per_elem.name}, r.part), 1);

    if strcmp(r.pred.type, 'source_specific')
        write_rule(fr, label, r, 0, 'n/a', NaN, NaN, '', '', -1, '', '', 0, ...
                   'source_specific_predicate_not_applicable_to_element_aggregate');
        acc.excl_ss = acc.excl_ss + 1;
        return;
    end
    if isempty(j)
        write_rule(fr, label, r, 0, 'n/a', NaN, NaN, '', '', -1, '', '', 0, ...
                   'no_writeback_event_on_this_element');
        acc.excl_nowb = acc.excl_nowb + 1;
        return;
    end

    rows = per_elem(j).rows;
    n = numel(rows);
    pol = {'FIRST', 'LAST', 'ALL'};
    for pi = 1:3
        switch pol{pi}
            case 'FIRST', sel = rows(1);
            case 'LAST',  sel = rows(end);
            case 'ALL',   sel = rows;
        end
        [av, rv, Dh, Bh, Ds, Bs, evalable, why] = verdicts(r.pred, sel);
        agree = -1;
        if evalable, agree = double(strcmp(av, rv)); end
        write_rule(fr, label, r, n, pol{pi}, Dh, Bh, av, rv, agree, Ds, Bs, ...
                   double(evalable), why);
        if evalable
            acc.n(pi) = acc.n(pi) + 1;
            if agree == 0
                acc.dis(pi) = acc.dis(pi) + 1;
                if strcmp(av, 'block') && strcmp(rv, 'admit')
                    acc.a_viol_r_sat(pi) = acc.a_viol_r_sat(pi) + 1;
                else
                    acc.a_sat_r_viol(pi) = acc.a_sat_r_viol(pi) + 1;
                end
            elseif strcmp(av, 'admit')
                acc.both_sat(pi) = acc.both_sat(pi) + 1;
            else
                acc.both_viol(pi) = acc.both_viol(pi) + 1;
            end
        else
            acc.undef(pi) = acc.undef(pi) + 1;
        end
    end
end


function [av, rv, Dh, Bh, Ds, Bs, evalable, why] = verdicts(pred, sel)
%VERDICTS  Arriving and retained verdicts over the selected event(s).
%   ALL-policy: satisfied iff satisfied at every event, and undefined if ANY
%   event is undefined -- an undefined magnitude cannot be passed over.
    Dh = NaN; Bh = NaN; Ds = ''; Bs = ''; why = '';
    aok = true; rok = true; evalable = true;
    for i = 1:numel(sel)
        s = sel{i};
        if i == 1 || ~strcmp(s.D_status, 'ok'), Ds = s.D_status; end
        if i == 1 || ~strcmp(s.B_status, 'ok'), Bs = s.B_status; end
        if ~strcmp(s.D_status, 'ok') || ~strcmp(s.B_status, 'ok')
            evalable = false;
            why = sprintf('undefined_magnitude:D=%s,B=%s', s.D_status, s.B_status);
        end
        [ta, sa] = evaluate_rule(pred, [], s.D_hw);
        [tr, sb] = evaluate_rule(pred, [], s.B_hw);
        if ~strcmp(sa, 'ok') || ~strcmp(sb, 'ok')
            evalable = false;
            why = sprintf('evaluate_rule:%s/%s', sa, sb);
        end
        aok = aok && ta;
        rok = rok && tr;
        if i == numel(sel), Dh = s.D_hw; Bh = s.B_hw; end
    end
    if numel(sel) == 1, Dh = sel{1}.D_hw; Bh = sel{1}.B_hw; end
    av = vd(aok); rv = vd(rok);
    if ~evalable, av = ''; rv = ''; end
end


% ===================== io / plumbing =====================

function emit_event(fe, label, dom, w, is_scoped)
    fprintf(fe, ['%s,%s,%s,%d,%d,%s,%s,%s,%s,' ...
                 '%.10g,%.10g,%.10g,%s,%.10g,%s,' ...
                 '%.10g,%.10g,%.10g,%s,%.10g,%.10g,%.10g,%s,' ...
                 '%.10g,%d,%d,%d,%.6g,%d,%d\n'], ...
        label, dom, w.element, double(is_scoped), w.step, w.relation_id, ...
        w.source, w.upr_type, w.mode, ...
        w.D_hw, w.D_lo, w.D_hi, w.D_status, w.Din_hw, w.Din_status, ...
        w.L_hw, w.L_lo, w.L_hi, w.L_status, ...
        w.B_hw, w.B_lo, w.B_hi, w.B_status, ...
        w.ratio, w.within_D, w.within_L, w.eq_cap, w.dev, w.active, ...
        double(w.stripped));
end

function write_rule(fr, label, r, n, pol, Dh, Bh, av, rv, agree, Ds, Bs, ev, why)
    fprintf(fr, '%s,%s,%s,%s,"%s",%g,%d,%s,%.10g,%.10g,%s,%s,%d,%s,%s,%d,%s\n', ...
        label, r.domain, r.id, r.part, r.desc, r.eps, n, pol, ...
        Dh, Bh, av, rv, agree, Ds, Bs, ev, why);
end

function a = init_acc()
    z = zeros(1, 3);
    a = struct('n', z, 'dis', z, 'both_sat', z, 'both_viol', z, ...
               'a_viol_r_sat', z, 'a_sat_r_viol', z, 'undef', z, ...
               'excl_ss', 0, 'excl_nowb', 0, ...
               'ev', 0, 'ev_scoped', 0, 'ev_active', 0, 'ev_eqcap', 0, ...
               'ev_within_D', 0, 'ev_cmp', 0, 'ev_empty', 0, 'ev_stripped', 0);
end

function a = tally_event(a, w, is_scoped)
    a.ev = a.ev + 1;
    if is_scoped, a.ev_scoped = a.ev_scoped + 1; end
    if w.stripped, a.ev_stripped = a.ev_stripped + 1; end
    if strcmp(w.B_status, 'infeasible'), a.ev_empty = a.ev_empty + 1; end
    if w.eq_cap >= 0, a.ev_cmp = a.ev_cmp + 1; end
    if w.eq_cap == 1, a.ev_eqcap = a.ev_eqcap + 1; end
    if w.within_D == 1, a.ev_within_D = a.ev_within_D + 1; end
    if w.active == 1, a.ev_active = a.ev_active + 1; end
end

function report(a, ev_csv, rule_csv)
    pol = {'FIRST', 'LAST', 'ALL'};
    fprintf('\n============ RQ1, intended comparison: arriving vs ACTUAL RETAINED ============\n');
    fprintf('  writeback events measured           : %d  (on scoped elements: %d)\n', a.ev, a.ev_scoped);
    fprintf('  ... incoming image had a constraint block stripped : %d\n', a.ev_stripped);
    fprintf('  ... retained set INFEASIBLE (empty, not zero)      : %d\n', a.ev_empty);
    fprintf('  ... restriction ACTIVE (B strictly narrower than D): %d\n', a.ev_active);
    fprintf('  intersection identity B = D cap L, on the element dim:\n');
    fprintf('        comparable events %d, identity holds on %d, B within D on %d\n', ...
            a.ev_cmp, a.ev_eqcap, a.ev_within_D);
    fprintf('\n  rule rows excluded: source_specific %d, no writeback event %d\n', ...
            a.excl_ss, a.excl_nowb);
    for i = 1:3
        fprintf('\n  --- policy %s ---\n', pol{i});
        fprintf('    evaluable rule rows        : %d   (undefined, excluded: %d)\n', a.n(i), a.undef(i));
        fprintf('    readings DISAGREE          : %d / %d\n', a.dis(i), a.n(i));
        fprintf('      arriving viol / retained sat : %d\n', a.a_viol_r_sat(i));
        fprintf('      arriving sat  / retained viol: %d\n', a.a_sat_r_viol(i));
        fprintf('    both satisfied / both violated : %d / %d\n', a.both_sat(i), a.both_viol(i));
    end
    fprintf('\n  wrote %s\n        %s\n', ev_csv, rule_csv);
end

function t = tri(c), if c, t = 1; else, t = 0; end, end
function s = vd(tf), if tf, s = 'admit'; else, s = 'block'; end, end
function y = ok4(varargin)
    y = true;
    for i = 1:numel(varargin), y = y && strcmp(varargin{i}, 'ok'); end
end


function R = rules_table_intended()
%RULES_TABLE_INTENDED  The SAME declared rules and the SAME thresholds as
%   experiments/declared_rules.m and rules/RULES.md. Nothing is tuned, added,
%   dropped or re-thresholded for this measurement; if RULES.md changes, both
%   tables change with it.
    R = struct('domain', {}, 'id', {}, 'part', {}, 'pred', {}, 'eps', {}, 'desc', {});
    add = @(d, i, p, pr, e, ds) struct('domain', d, 'id', i, 'part', p, ...
                                       'pred', pr, 'eps', e, 'desc', ds);

    R(end+1) = add('automotive','R-AUTO-1','T_motor_max', norm_threshold(20), 20, 'norm_threshold(20 K)');
    R(end+1) = add('automotive','R-AUTO-2','P_min', conjunction(norm_threshold(6), negation(uncertainty_free())), 6, 'conjunction(norm_threshold(6 kW), negation(uncertainty_free))');
    R(end+1) = add('automotive','R-AUTO-3','K_min', source_specific('P_motor', norm_threshold(1.5), 'T_batt', norm_threshold(3)), 1.5, 'source_specific(P_motor<=1.5, T_batt<=3)');

    R(end+1) = add('railway','R-RAIL-1','d_brake_max', norm_threshold(200), 200, 'norm_threshold(200 m)');
    R(end+1) = add('railway','R-RAIL-2','cant_max', conjunction(norm_threshold(20), negation(uncertainty_free())), 20, 'conjunction(norm_threshold(20 mm), negation(uncertainty_free))');
    R(end+1) = add('railway','R-RAIL-3','d_brake_max', source_specific('delta_cant', norm_threshold(50), 'f_contam', norm_threshold(150)), 50, 'source_specific(delta_cant<=50, f_contam<=150)');

    R(end+1) = add('medical','R-MED-1','P_max', norm_threshold(15), 15, 'norm_threshold(15 mmHg)');
    R(end+1) = add('medical','R-MED-2','CO_min', conjunction(norm_threshold(1.0), negation(uncertainty_free())), 1.0, 'conjunction(norm_threshold(1.0 L/min), negation(uncertainty_free))');
    R(end+1) = add('medical','R-MED-3','C_max', source_specific('P_sys', norm_threshold(20), 'P_dia', norm_threshold(20)), 20, 'source_specific(P_sys<=20, P_dia<=20)');

    R(end+1) = add('satellite','R-SAT-1','SOC_min', norm_threshold(8), 8, 'norm_threshold(8 %)');
    R(end+1) = add('satellite','R-SAT-2','mem_max', conjunction(norm_threshold(64), negation(uncertainty_free())), 64, 'conjunction(norm_threshold(64 MB), negation(uncertainty_free))');
    R(end+1) = add('satellite','R-SAT-3','f_min', source_specific('P_solar', norm_threshold(5), 'theta_err', norm_threshold(2)), 2, 'source_specific(P_solar<=5, theta_err<=2)');

    R(end+1) = add('building_hvac','R-HVAC-1','T_max', norm_threshold(2.0), 2.0, 'norm_threshold(2.0 K)');
    R(end+1) = add('building_hvac','R-HVAC-2','U_max', conjunction(norm_threshold(0.05), negation(uncertainty_free())), 0.05, 'conjunction(norm_threshold(0.05 W/m2K), negation(uncertainty_free))');
    R(end+1) = add('building_hvac','R-HVAC-3','T_max', source_specific('C_CO2', norm_threshold(1.0), 'T_room', norm_threshold(2.0)), 1.0, 'source_specific(C_CO2<=1.0, T_room<=2.0)');

    R(end+1) = add('robot_welding','R-ROB-1','tol_r', norm_threshold(0.5), 0.5, 'norm_threshold(0.5 mm)');
    R(end+1) = add('robot_welding','R-ROB-2','m_max', conjunction(norm_threshold(0.3), negation(uncertainty_free())), 0.3, 'conjunction(norm_threshold(0.3 kg), negation(uncertainty_free))');
    R(end+1) = add('robot_welding','R-ROB-3','tol_r', source_specific('tau_1', norm_threshold(0.2), 'err_y', norm_threshold(0.5)), 0.2, 'source_specific(tau_1<=0.2, err_y<=0.5)');

    R(end+1) = add('wind_turbine','R-WIND-1','P_elec_min', norm_threshold(2000), 2000, 'norm_threshold(2000 W)');
    R(end+1) = add('wind_turbine','R-WIND-2','u_max', conjunction(norm_threshold(0.25), negation(uncertainty_free())), 0.25, 'conjunction(norm_threshold(0.25 m), negation(uncertainty_free))');
    R(end+1) = add('wind_turbine','R-WIND-3','N_min', source_specific('v_hub', norm_threshold(10), 'M_blade', norm_threshold(5)), 5, 'source_specific(v_hub<=10, M_blade<=5)');

    R(end+1) = add('smart_grid','R-GRID-1','f_min', norm_threshold(0.2), 0.2, 'norm_threshold(0.2 Hz)');
    R(end+1) = add('smart_grid','R-GRID-2','S_max', conjunction(norm_threshold(10), negation(uncertainty_free())), 10, 'conjunction(norm_threshold(10 MVA), negation(uncertainty_free))');
    R(end+1) = add('smart_grid','R-GRID-3','P_min', source_specific('P_bess', norm_threshold(2), 'V_bus', norm_threshold(5)), 2, 'source_specific(P_bess<=2, V_bus<=5)');

    R(end+1) = add('water_process','R-WATER-1','pH_max', norm_threshold(0.3), 0.3, 'norm_threshold(0.3 pH)');
    R(end+1) = add('water_process','R-WATER-2','Cl_max', conjunction(norm_threshold(0.5), negation(uncertainty_free())), 0.5, 'conjunction(norm_threshold(0.5 mg/L), negation(uncertainty_free))');
    R(end+1) = add('water_process','R-WATER-3','T_max', source_specific('FIT101', norm_threshold(5), 'XMEAS21', norm_threshold(10)), 5, 'source_specific(FIT101<=5, XMEAS21<=10)');

    R(end+1) = add('deltaiot','R-IOT-1','SNR_m4_gw', norm_threshold(0.3), 0.3, 'norm_threshold(0.3 dB)');
    R(end+1) = add('deltaiot','R-IOT-2','SNR_m4_gw', conjunction(norm_threshold(1.0), negation(uncertainty_free())), 1.0, 'conjunction(norm_threshold(1.0 dB), negation(uncertainty_free))');
    R(end+1) = add('deltaiot','R-IOT-3','SNR_m4_gw', source_specific('SNR_m13_m11', norm_threshold(0.2), 'SNR_m3_gw', norm_threshold(0.5)), 0.2, 'source_specific(SNR_m13_m11<=0.2, SNR_m3_gw<=0.5)');

    R(end+1) = add('brake_caliper','R-BRAKE-1','c_max', norm_threshold(2.0), 2.0, 'norm_threshold(2.0 mm)');
    R(end+1) = add('brake_caliper','R-BRAKE-2','c_max', conjunction(norm_threshold(4.0), negation(uncertainty_free())), 4.0, 'conjunction(norm_threshold(4.0 mm), negation(uncertainty_free))');
    R(end+1) = add('brake_caliper','R-BRAKE-3','c_max', source_specific('d_disc', norm_threshold(1.5)), 1.5, 'source_specific(d_disc<=1.5)');
end
