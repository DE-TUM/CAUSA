function declared_rules(outCsv)
%DECLARED_RULES  Evaluate engineer-declared scoping rules under both readings.
%
%   Item 6. Two to three rules per domain, declared in rules/RULES.md with a
%   rationale each, at least one source_specific and one conjunction per
%   domain. Each rule is evaluated under BOTH readings of SCOPING_RULES.md:
%
%     PASS 1  the operational guard, a PRECONDITION on a step.
%             magnitude = rho_e = retained_extent(res, part)
%             (the gate's own per-edge exact magnitude, MAX over incoming
%             edges, SEMANTICS.md 7.3)
%
%     PASS 2  the declarative invariant, a POSTCONDITION on a run.
%             magnitude = r_e = delivered_extent(res, part)
%             (the compound delivered image, quantity (A), SEMANTICS.md 1)
%
%   Reported per rule per corpus: both verdicts, rho_e, r_e, the graded
%   violation v_e = r_e - eps, its guard analogue v_rho = rho_e - eps, and the
%   sources ranked by attribution.
%
%   THRESHOLDS ARE DECLARED, NOT FITTED. Every eps is a round number in the
%   element's physical unit, chosen for the engineering rationale recorded in
%   rules/RULES.md, and fixed in RULES below. They are not tuned per corpus:
%   the same eps is applied to v1 and v2, which is why some rules flip verdict
%   between corpora.
%
%   SOURCE-SPECIFIC UNDER PASS 1. A source_specific predicate binds a separate
%   sub-predicate per source. Pass 2 can honour that: delivered_extent returns
%   per-source contributions A_e(s). Pass 1 CANNOT -- the guard magnitude is a
%   property of an edge, not of a root source several hops upstream, and it is
%   source-insensitive by construction (SEMANTICS.md 7.4: r_e currently
%   measures (B), not (A)). So under pass 1 every named source is tested
%   against the SAME rho_e. Those rows are marked degenerate_under_guard=1.
%   That is a result, not a workaround.
%
%   Read-only with respect to attribution, gate and traversal code.

    if nargin < 1
        outCsv = fullfile(mmscore.repoRoot(),'paper','icsa2027','eval','rq1_declared_rules.csv');
    end
    startup();
    addpath(fullfile(mmscore.repoRoot(),'phase2-gate'));
    addpath(fullfile(mmscore.repoRoot(),'phase2-gate','shims'));
    warning('off','all');

    SCR = fileparts(mfilename('fullpath'));
    v1  = getenv('MMSCORE_V1_DIR');
    if isempty(v1), v1 = fullfile(SCR,'..','..','committed_corpus','CPS-MMS-dataset'); end

    R = rules_table();

    f = fopen(outCsv,'w');
    fprintf(f, ['corpus,domain,rule_id,part,predicate,eps,guard_rho_e,invariant_r_e,' ...
                'guard_verdict,invariant_verdict,readings_agree,v_e,v_rho,' ...
                'degenerate_under_guard,admits_but_aggregate_violates,r_e_undefined,' ...
                'ranked_sources,rationale,invariant_guarantee\n']);

    n = struct('rows',0,'disagree',0,'degen',0,'guard_admit',0,'inv_admit',0,'accum',0,'undef',0, ...
               'undef_verdict',0,'malformed',0,'not_guaranteed',0);
    % OD2: every malformed rule's entries, with each evaluated root entry's result
    [od, ob] = fileparts(outCsv);
    fm = fopen(fullfile(od, [ob '_malformed_entries.csv']), 'w');
    fprintf(fm, 'corpus,domain,rule_id,part,reading,source,kind,a,eps,result\n');

    sets = { {'v1_COMMITTED', v1}, {'v2_REBUILT', fullfile(mmscore.repoRoot(),'data','CPS-MMS-dataset')} };
    for si = 1:numel(sets)
        label = sets{si}{1}; dataDir = sets{si}{2};
        if exist(dataDir,'dir') ~= 7
            fprintf('  [%s] missing %s -- skipped\n', label, dataDir); continue;
        end
        doms = mmscore.io.corpus();
        for di = 1:numel(doms)
            dom  = doms(di);
            json = fullfile(dataDir, dom.json_file);
            if exist(json,'file') ~= 2, continue; end
            idx = find(strcmp({R.domain}, dom.name));
            if isempty(idx), continue; end
            try
                res = mmscore.prop.runScenario(json, dom.scenario_id, make_run_opts(dom));
            catch ME
                fprintf('  [%s/%s] run failed: %s\n', label, dom.name, ME.message); continue;
            end
            for ri = idx(:)'
                n = emit_rule(f, fm, label, R(ri), res, n);
            end
        end
    end

    fclose(f); fclose(fm);
    fprintf('\n================ declared scoping rules ================\n');
    fprintf('  rules x corpus rows              : %d\n', n.rows);
    fprintf('  rows with an UNDEFINED verdict (either reading; OD2) : %d (of which malformed rules: %d)\n', n.undef_verdict, n.malformed);
    fprintf('  readings DISAGREE on (both defined) : %d of %d\n', n.disagree, n.rows - n.undef_verdict);
    fprintf('  source_specific degenerate under the guard : %d\n', n.degen);
    fprintf('  guard admits / invariant admits  : %d / %d\n', n.guard_admit, n.inv_admit);
    fprintf('  ADMITTED while the aggregate r_e exceeds the same eps : %d\n', n.accum);
    fprintf('  rows where r_e is undefined : %d\n', n.undef);
    fprintf('  rows whose invariant reading is not_guaranteed : %d\n', n.not_guaranteed);
    fprintf('  wrote %s\n', outCsv);
end


function n = emit_rule(f, fm, label, r, res, n)
    part = r.part;

    rho = NaN; try, rho = retained_extent(res, part);  catch, end
    re  = NaN; per = struct('source',{},'contribution',{});
    % OD2 F27: a failed delivered_extent leaves the per-source readings
    % UNDEFINED (NaN marker), not an empty list that every entry skips.
    % OD2 F13 / OD2b B6 label of the reading, output only (no value changes):
    % 'not_guaranteed' where r_e excludes linearisation remainders.
    dinfo = struct('guarantee', 'undefined');
    try, [re, per, dinfo] = delivered_extent(res, part); catch, per = NaN; end
    if isnumeric(re) && isnan(re), per = NaN; dinfo.guarantee = 'undefined'; end

    % ---- sources ranked by attribution ----
    ranked = '';
    try
        [~,~,w] = query_backward_weighted(res, part);
        if ~isempty(w)
            vals = arrayfun(@(x) x.weight_raw, w);
            [~,ord] = sort(vals,'descend');
            k = min(3,numel(ord)); parts_ = cell(1,k);
            for i=1:k
                parts_{i} = sprintf('%s=%.4g', w(ord(i)).source, vals(ord(i)));
            end
            ranked = strjoin(parts_,'; ');
        end
    catch
    end

    degen = 0;
    if strcmp(r.pred.type,'source_specific')
        degen = 1;
        [gv, iv, epsdesc, malformed] = eval_source_specific(fm, label, r, res, rho, per);
        epsrep = min_eps(r.pred);
    else
        malformed = false;
        epsrep  = r.eps;
        epsdesc = sprintf('%g', r.eps);
        [tg, sg] = evaluate_rule(r.pred, [], rho);
        [ti, si] = evaluate_rule(r.pred, [], re);
        gv = verdict(tg, sg);
        iv = verdict(ti, si);
    end

    % OD2: admit | block | undefined. Agreement is defined only when both
    % readings are; an undefined row is counted on its own, never as agreeing
    % or disagreeing.
    both_def = ~strcmp(gv, 'undefined') && ~strcmp(iv, 'undefined');
    agree = both_def && strcmp(gv, iv);
    if both_def, agree_s = sprintf('%d', agree); else, agree_s = 'undefined'; end
    v_e   = re  - epsrep;
    v_rho = rho - epsrep;

    % The accumulation case (SCOPING_RULES.md 2): a per-source rule can be
    % satisfied by every source individually while the AGGREGATE delivered
    % extent is far past the same threshold. Named, not hidden.
    accum = strcmp(iv,'admit') && ~isnan(re) && (re > epsrep);
    undef = isnan(re);
    % OD2: the flag is about an ADMIT verdict; with an undefined invariant
    % verdict it is undefined too, not 0.
    if strcmp(iv, 'undefined'), accum_s = 'undefined'; else, accum_s = sprintf('%d', accum); end

    n.rows = n.rows + 1;
    if accum, n.accum = n.accum + 1; end
    if undef, n.undef = n.undef + 1; end
    if both_def && ~agree, n.disagree = n.disagree + 1; end
    if ~both_def, n.undef_verdict = n.undef_verdict + 1; end
    if malformed, n.malformed = n.malformed + 1; end
    if degen,  n.degen    = n.degen + 1; end
    if strcmp(gv,'admit'), n.guard_admit = n.guard_admit + 1; end
    if strcmp(iv,'admit'), n.inv_admit   = n.inv_admit + 1; end
    if strcmp(dinfo.guarantee, 'not_guaranteed'), n.not_guaranteed = n.not_guaranteed + 1; end

    fprintf(f, '%s,%s,%s,%s,"%s",%s,%.10g,%.10g,%s,%s,%s,%.10g,%.10g,%d,%s,%d,"%s","%s",%s\n', ...
        label, r.domain, r.id, part, r.desc, epsdesc, rho, re, gv, iv, agree_s, ...
        v_e, v_rho, degen, accum_s, undef, ranked, r.why, dinfo.guarantee);

    fprintf('  [%s] %-10s %-14s %-12s guard=%-5s invariant=%-5s  rho=%-10.5g r_e=%-10.5g v_e=%+.4g%s\n', ...
        label, r.id, r.domain, part, gv, iv, rho, re, v_e, ternary(both_def && ~agree,' <-- DISAGREE',''));
end


function [gv, iv, epsdesc, malformed] = eval_source_specific(fm, label, r, res, rho, per)
%EVAL_SOURCE_SPECIFIC  Per-source under pass 2; degenerate under pass 1.
%   Pass 2 tests each named source's sub-predicate against that source's own
%   contribution A_e(s). Pass 1 has no per-source magnitude to offer, so every
%   named source is tested against the same rho_e -- which is precisely why
%   these rows are flagged degenerate_under_guard.
%   OD2 (eval_fix/od2/PREREG.md §1.3): an entry must name a ROOT source. A
%   root with no path to the part has a_e(s) = 0, a defined value, and is
%   evaluated as 0 (it used to be skipped as "vacuously satisfied"). A name
%   that is not a root makes the rule MALFORMED: undefined in both readings.
%   Each malformed rule's entries -- with every evaluated root entry's value
%   and result -- go to the _malformed_entries sidecar.
    pred = r.pred;
    E = pred.entries; descs = cell(1,numel(E));
    for i = 1:numel(E)
        descs{i} = sprintf('%s<=%g', E(i).source, eps_of(E(i).predicate));
    end
    epsdesc = strjoin(descs, ' & ');
    [gst, gtf, GT] = eval_source_specific_entries(pred, [], res.scenario, rho);
    [ist, itf, IT] = eval_source_specific_entries(pred, per, res.scenario);
    gv = verdict(gtf, gst);
    iv = verdict(itf, ist);
    malformed = strcmp(gst, 'malformed') || strcmp(ist, 'malformed');
    if malformed
        rd = {'guard_rho_e', GT; 'invariant_a_e', IT};
        for k = 1:2
            T = rd{k, 2};
            for i = 1:numel(T)
                fprintf(fm, '%s,%s,%s,%s,%s,%s,%s,%.10g,%.10g,%s\n', label, r.domain, r.id, r.part, ...
                    rd{k, 1}, T(i).source, T(i).kind, T(i).a, T(i).eps, T(i).result);
            end
        end
    end
end


function e = eps_of(p)
    e = NaN;
    if isfield(p,'epsilon'), e = p.epsilon;
    elseif isfield(p,'children')
        for i=1:numel(p.children)
            c = eps_of(p.children{i});
            if ~isnan(c) && (isnan(e) || c < e), e = c; end
        end
    elseif isfield(p,'child'), e = eps_of(p.child);
    end
end

function e = min_eps(pred)
    e = NaN;
    if strcmp(pred.type,'source_specific')
        for i=1:numel(pred.entries)
            c = eps_of(pred.entries(i).predicate);
            if ~isnan(c) && (isnan(e) || c < e), e = c; end
        end
    else
        e = eps_of(pred);
    end
end

function s = verdict(tf, st)
%VERDICT  admit | block | undefined (OD2: an undefined reading is never a
%   verdict, so it is never counted as holding or as violated).
    if nargin > 1 && ~strcmp(st, 'ok'), s = 'undefined'; return; end
    if tf, s = 'admit'; else, s = 'block'; end
end

function s = ternary(c,a,b)
    if c, s = a; else, s = b; end
end


function R = rules_table()
%RULES_TABLE  The declared rules. Mirrors rules/RULES.md exactly; if one
%   changes the other must change with it.
    R = struct('domain',{},'id',{},'part',{},'pred',{},'eps',{},'desc',{},'why',{});
    add = @(d,i,p,pr,e,ds,w) struct('domain',d,'id',i,'part',p,'pred',pr, ...
                                    'eps',e,'desc',ds,'why',w);

    % ---------------- automotive ----------------
    R(end+1) = add('automotive','R-AUTO-1','T_motor_max', norm_threshold(20), 20, ...
        'norm_threshold(20 K)', ...
        'Motor winding temperature may not be uncertain by more than 20 K, the margin between the insulation class limit and the thermal derating point.');
    R(end+1) = add('automotive','R-AUTO-2','P_min', ...
        conjunction(norm_threshold(6), negation(uncertainty_free())), 6, ...
        'conjunction(norm_threshold(6 kW), negation(uncertainty_free))', ...
        'Minimum available power may carry up to 6 kW of uncertainty, and a declared-zero figure is rejected as an unmodelled placeholder rather than a genuine bound.');
    R(end+1) = add('automotive','R-AUTO-3','K_min', ...
        source_specific('P_motor', norm_threshold(1.5), 'T_batt', norm_threshold(3)), 1.5, ...
        'source_specific(P_motor<=1.5, T_batt<=3)', ...
        'Torque-constant uncertainty from the motor itself is held tighter than from battery temperature, because the former is a supplier tolerance and the latter an operating condition.');

    % ---------------- railway ----------------
    R(end+1) = add('railway','R-RAIL-1','d_brake_max', norm_threshold(200), 200, ...
        'norm_threshold(200 m)', ...
        'Braking distance uncertainty must stay within 200 m, the ETCS supervised-location margin.');
    R(end+1) = add('railway','R-RAIL-2','cant_max', ...
        conjunction(norm_threshold(20), negation(uncertainty_free())), 20, ...
        'conjunction(norm_threshold(20 mm), negation(uncertainty_free))', ...
        'Cant deficiency may vary by 20 mm, the UIC track-tolerance band, and must be positively modelled rather than declared exact.');
    R(end+1) = add('railway','R-RAIL-3','d_brake_max', ...
        source_specific('delta_cant', norm_threshold(50), 'f_contam', norm_threshold(150)), 50, ...
        'source_specific(delta_cant<=50, f_contam<=150)', ...
        'Railhead contamination is allowed a wider band than cant error, because it is an environmental input rather than a maintained track geometry.');

    % ---------------- medical ----------------
    R(end+1) = add('medical','R-MED-1','P_max', norm_threshold(15), 15, ...
        'norm_threshold(15 mmHg)', ...
        'Arterial pressure uncertainty must stay within 15 mmHg, the threshold at which a reading changes clinical management.');
    R(end+1) = add('medical','R-MED-2','CO_min', ...
        conjunction(norm_threshold(1.0), negation(uncertainty_free())), 1.0, ...
        'conjunction(norm_threshold(1.0 L/min), negation(uncertainty_free))', ...
        'Cardiac output may carry 1 L/min of uncertainty and must be explicitly modelled, since a zero-uncertainty cardiac output is never a real measurement.');
    R(end+1) = add('medical','R-MED-3','C_max', ...
        source_specific('P_sys', norm_threshold(20), 'P_dia', norm_threshold(20)), 20, ...
        'source_specific(P_sys<=20, P_dia<=20)', ...
        'Compliance uncertainty is bounded equally from both pressure sources, since they enter through the same pulse-pressure difference.');

    % ---------------- satellite ----------------
    R(end+1) = add('satellite','R-SAT-1','SOC_min', norm_threshold(8), 8, ...
        'norm_threshold(8 %)', ...
        'State-of-charge uncertainty must stay within 8 percentage points, the depth-of-discharge reserve held for eclipse.');
    R(end+1) = add('satellite','R-SAT-2','mem_max', ...
        conjunction(norm_threshold(64), negation(uncertainty_free())), 64, ...
        'conjunction(norm_threshold(64 MB), negation(uncertainty_free))', ...
        'Memory-margin uncertainty is capped at one 64 MB page and must be positively declared, because an exact figure hides the downlink backlog.');
    R(end+1) = add('satellite','R-SAT-3','f_min', ...
        source_specific('P_solar', norm_threshold(5), 'theta_err', norm_threshold(2)), 2, ...
        'source_specific(P_solar<=5, theta_err<=2)', ...
        'Pointing error is held tighter than solar input because it is actively controlled by the ADCS, while insolation is not.');

    % ---------------- building_hvac ----------------
    R(end+1) = add('building_hvac','R-HVAC-1','T_max', norm_threshold(2.0), 2.0, ...
        'norm_threshold(2.0 K)', ...
        'Zone temperature uncertainty must stay within the 2 K comfort band of EN 16798.');
    R(end+1) = add('building_hvac','R-HVAC-2','U_max', ...
        conjunction(norm_threshold(0.05), negation(uncertainty_free())), 0.05, ...
        'conjunction(norm_threshold(0.05 W/m2K), negation(uncertainty_free))', ...
        'Envelope U-value may vary by 0.05 W/m2K, the certification tolerance, and must be modelled rather than taken from the datasheet as exact.');
    R(end+1) = add('building_hvac','R-HVAC-3','T_max', ...
        source_specific('C_CO2', norm_threshold(1.0), 'T_room', norm_threshold(2.0)), 1.0, ...
        'source_specific(C_CO2<=1.0, T_room<=2.0)', ...
        'CO2-driven demand ventilation is held tighter than the room sensor because it sets the airflow, which then drives the temperature.');

    % ---------------- robot_welding ----------------
    R(end+1) = add('robot_welding','R-ROB-1','tol_r', norm_threshold(0.5), 0.5, ...
        'norm_threshold(0.5 mm)', ...
        'Tool-centre-point radial tolerance must stay within 0.5 mm, the seam-tracking capture window.');
    R(end+1) = add('robot_welding','R-ROB-2','m_max', ...
        conjunction(norm_threshold(0.3), negation(uncertainty_free())), 0.3, ...
        'conjunction(norm_threshold(0.3 kg), negation(uncertainty_free))', ...
        'Payload mass uncertainty is capped at 0.3 kg and must be positively declared, because the gripper and fixture masses are never known exactly.');
    R(end+1) = add('robot_welding','R-ROB-3','tol_r', ...
        source_specific('tau_1', norm_threshold(0.2), 'err_y', norm_threshold(0.5)), 0.2, ...
        'source_specific(tau_1<=0.2, err_y<=0.5)', ...
        'Joint-1 torque is held tighter than lateral error because it is upstream of every other axis and its error is amplified along the arm.');

    % ---------------- wind_turbine ----------------
    R(end+1) = add('wind_turbine','R-WIND-1','P_elec_min', norm_threshold(2000), 2000, ...
        'norm_threshold(2000 W)', ...
        'Electrical power uncertainty must stay within 2 kW, the grid-code dispatch tolerance for a unit of this rating.');
    R(end+1) = add('wind_turbine','R-WIND-2','u_max', ...
        conjunction(norm_threshold(0.25), negation(uncertainty_free())), 0.25, ...
        'conjunction(norm_threshold(0.25 m), negation(uncertainty_free))', ...
        'Tip deflection may vary by 0.25 m, half the certified tower clearance, and must be modelled because blade stiffness degrades over life.');
    R(end+1) = add('wind_turbine','R-WIND-3','N_min', ...
        source_specific('v_hub', norm_threshold(10), 'M_blade', norm_threshold(5)), 5, ...
        'source_specific(v_hub<=10, M_blade<=5)', ...
        'Blade root moment is held tighter than hub wind speed because fatigue cycle count scales with the moment, not with the wind directly.');

    % ---------------- smart_grid ----------------
    R(end+1) = add('smart_grid','R-GRID-1','f_min', norm_threshold(0.2), 0.2, ...
        'norm_threshold(0.2 Hz)', ...
        'Frequency nadir uncertainty must stay within 0.2 Hz, the under-frequency load-shedding threshold.');
    R(end+1) = add('smart_grid','R-GRID-2','S_max', ...
        conjunction(norm_threshold(10), negation(uncertainty_free())), 10, ...
        'conjunction(norm_threshold(10 MVA), negation(uncertainty_free))', ...
        'Apparent-power headroom may carry 10 MVA and must be positively declared, because a transformer rating quoted exactly ignores ambient derating.');
    R(end+1) = add('smart_grid','R-GRID-3','P_min', ...
        source_specific('P_bess', norm_threshold(2), 'V_bus', norm_threshold(5)), 2, ...
        'source_specific(P_bess<=2, V_bus<=5)', ...
        'Storage dispatch is held tighter than bus voltage because it is directly commanded, whereas the voltage is an outcome of the power flow.');

    % ---------------- water_process ----------------
    R(end+1) = add('water_process','R-WATER-1','pH_max', norm_threshold(0.3), 0.3, ...
        'norm_threshold(0.3 pH)', ...
        'pH uncertainty must stay within 0.3 units, the regulatory reporting tolerance for treated water.');
    R(end+1) = add('water_process','R-WATER-2','Cl_max', ...
        conjunction(norm_threshold(0.5), negation(uncertainty_free())), 0.5, ...
        'conjunction(norm_threshold(0.5 mg/L), negation(uncertainty_free))', ...
        'Residual chlorine may vary by 0.5 mg/L and must be positively modelled, because the residual decays between dosing and the sample point.');
    R(end+1) = add('water_process','R-WATER-3','T_max', ...
        source_specific('FIT101', norm_threshold(5), 'XMEAS21', norm_threshold(10)), 5, ...
        'source_specific(FIT101<=5, XMEAS21<=10)', ...
        'Inlet flow is held tighter than the coolant valve position because it is the manipulated variable and the valve merely follows it.');

    % ---------------- deltaiot ----------------
    R(end+1) = add('deltaiot','R-IOT-1','SNR_m4_gw', norm_threshold(0.3), 0.3, ...
        'norm_threshold(0.3 dB)', ...
        'Gateway SNR uncertainty must stay within 0.3 dB to keep the packet-loss model inside its calibrated range.');
    R(end+1) = add('deltaiot','R-IOT-2','SNR_m4_gw', ...
        conjunction(norm_threshold(1.0), negation(uncertainty_free())), 1.0, ...
        'conjunction(norm_threshold(1.0 dB), negation(uncertainty_free))', ...
        'A 1 dB band is tolerated at the gateway, but a zero-uncertainty link budget is rejected because interference is never absent.');
    R(end+1) = add('deltaiot','R-IOT-3','SNR_m4_gw', ...
        source_specific('SNR_m13_m11', norm_threshold(0.2), 'SNR_m3_gw', norm_threshold(0.5)), 0.2, ...
        'source_specific(SNR_m13_m11<=0.2, SNR_m3_gw<=0.5)', ...
        'The multi-hop relay is held tighter than the direct link because its error compounds over every hop before reaching the gateway.');

    % ---------------- brake_caliper ----------------
    R(end+1) = add('brake_caliper','R-BRAKE-1','c_max', norm_threshold(2.0), 2.0, ...
        'norm_threshold(2.0 mm)', ...
        'Caliper clearance uncertainty must stay within 2 mm, the pad-retraction gap that keeps the pad off the disc when released.');
    R(end+1) = add('brake_caliper','R-BRAKE-2','c_max', ...
        conjunction(norm_threshold(4.0), negation(uncertainty_free())), 4.0, ...
        'conjunction(norm_threshold(4.0 mm), negation(uncertainty_free))', ...
        'A 4 mm band is the absolute assembly limit, and a declared-zero clearance is rejected because it would mean the stack-up was never analysed.');
    R(end+1) = add('brake_caliper','R-BRAKE-3','c_max', ...
        source_specific('d_disc', norm_threshold(1.5)), 1.5, ...
        'source_specific(d_disc<=1.5)', ...
        'Hot disc thickness is the dominant contributor to clearance and is held to the supplier drawing tolerance of 1.5 mm.');
end
