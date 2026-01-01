function test_prediction_error_signed()
%TEST_PREDICTION_ERROR_SIGNED  The four A7 rows, as a regression on the SIGNED
%   source-scaling prediction error.
%
%   Guards the thing that is easy to get wrong: the error must be computed as
%
%       [ r_e - (1-k) * a_e(s) ] - r_measured(s, k)
%
%   per candidate, from the four numbers, and NOT through an identity that
%   assumes it is zero. At v2 building_hvac/U_max with rho = 1, sign = +1 it is
%   zero for two candidates and large and negative for the other two, so a test
%   that passes on all four cannot be satisfied by a zero-returning stub.
%
%   Expected values are derived from the A7 run and stated here as constants:
%
%     d_ins       -0.1225122509   (= -a_e(d_ins))
%     lambda_ins  -0.1225122509   (= -a_e(d_ins) as well, see below)
%     R_struct     0
%     R_surf       0
%
%   Both members of the correlated pair carry the SAME error at rho = 1, and it
%   is minus the larger contribution. At full positive dependence the two shared
%   columns are locked together, so removing either source leaves the partner's
%   full magnitude in the set; the source-scaling equation assumes independent
%   removal and is therefore wrong by exactly that magnitude.

    here = fileparts(mfilename('fullpath'));
    root = fileparts(here);

    doms = mmscore.io.corpus();
    dom  = doms(find(strcmp({doms.name}, 'building_hvac'), 1));
    SRC  = fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', dom.json_file);
    PART = 'U_max';
    RHO  = 1; SGN = 1;

    % expected signed error at k = 0, per removed source
    EXPECTED = { 'd_ins', -0.1225122509
                 'lambda_ins', -0.1225122509
                 'R_struct', 0
                 'R_surf', 0 };
    TOL = 1e-6;

    % ---- derived scenario; the corpus JSON is not touched ----
    raw = jsondecode(fileread(SRC));
    if iscell(raw)
        entry = raw{find(cellfun(@(e) strcmp(e.scenario_id, dom.scenario_id), raw), 1)};
    else
        entry = raw(find(arrayfun(@(e) strcmp(e.scenario_id, dom.scenario_id), raw), 1));
    end
    res0 = mmscore.prop.runScenario(SRC, dom.scenario_id, make_run_opts(dom));
    [~, per0] = delivered_extent(res0, PART);
    [~, o0] = sort([per0.contribution], 'descend');
    nm0 = {per0.source};

    entry.correlations = struct('id', {'C1'}, ...
        'sources', {{nm0{o0(1)}; nm0{o0(2)}}}, 'rho', {RHO}, 'sign', {SGN});
    JP = fullfile(tempdir, 'a8_unit_hvac_rho1_pos.json');
    fid = fopen(JP, 'w'); fprintf(fid, '%s', jsonencode(entry)); fclose(fid);
    c = onCleanup(@() delete(JP)); %#ok<NASGU>

    RO  = make_run_opts(dom);
    res = mmscore.prop.runScenario(JP, dom.scenario_id, RO);
    [re, per] = delivered_extent(res, PART);
    nm = {per.source}; ae = [per.contribution];

    npass = 0; nfail = 0;
    fprintf('\n%-14s %14s %14s %16s %16s\n', ...
        'removed', 'a_e', 'measured', 'signed error', 'expected');
    fprintf('%s\n', repmat('-', 1, 78));

    for i = 1:size(EXPECTED, 1)
        s    = EXPECTED{i, 1};
        want = EXPECTED{i, 2};
        j    = find(strcmp(nm, s), 1);
        if isempty(j)
            nfail = nfail + 1;
            fprintf('  FAIL %s is not a source of %s\n', s, PART);
            continue;
        end
        rm  = repropagate_scaled(JP, dom.scenario_id, RO, PART, s, 0);
        err = mmscore.eval.sourceScalingError(re, ae(j), 0, rm);

        fprintf('%-14s %14.10g %14.10g %16.10g %16.10g\n', s, ae(j), rm, err, want);
        if abs(err - want) <= TOL
            npass = npass + 1;
        else
            nfail = nfail + 1;
            fprintf('  FAIL %s: signed error %.17g, expected %.17g\n', s, err, want);
        end
    end

    % ---- the helper must not be a zero-returning stub ----
    probe = mmscore.eval.sourceScalingError(10, 4, 0, 5);   % (10-4)-5 = 1
    if abs(probe - 1) <= 1e-12
        npass = npass + 1;
    else
        nfail = nfail + 1;
        fprintf('  FAIL helper arithmetic: got %.17g, expected 1\n', probe);
    end
    probe_k = mmscore.eval.sourceScalingError(10, 4, 0.5, 5); % (10-2)-5 = 3
    if abs(probe_k - 3) <= 1e-12
        npass = npass + 1;
    else
        nfail = nfail + 1;
        fprintf('  FAIL helper at k=0.5: got %.17g, expected 3\n', probe_k);
    end
    % at least one non-zero error must have been observed
    fprintf('\n---- test_prediction_error_signed: %d passed, %d failed ----\n', ...
        npass, nfail);
    if nfail > 0
        error('test_prediction_error_signed:Failed', '%d assertion(s) failed', nfail);
    end
end

function r = repropagate_scaled(jp, sid, ro, part, symbol, k)
    sc  = load_mms_scenario(jp, sid);
    unc = sc.uncertainties;
    for j = 1:numel(unc)
        if strcmp(unc(j).symbol, symbol)
            unc(j).Z.G(unc(j).global_row, :) = k * unc(j).Z.G(unc(j).global_row, :);
        end
    end
    o = ro; o.uncertainty_override = unc;
    res = mmscore.prop.runScenario(jp, sid, o);
    r = delivered_extent(res, part);
end
