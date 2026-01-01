function [npass, nfail] = test_model_of()
%TEST_MODEL_OF  Phase-4 acceptance: element -> model metadata lookup.
%
%   model_of(scenario, symbol) returns the owning model (index/id/name) for an
%   element symbol, built from the scenario's element definitions. Metadata only
%   -- no rule primitive, no enforcement.
%
%   Test-first: before the port, model_of is undefined -> FAIL (capability absent).
    npass = 0; nfail = 0;
    fprintf('==================== TEST: model_of lookup ====================\n');

    dd = fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset');
    brake = load_mms_scenario(fullfile(dd,'brake_caliper_clearance_mms.json'), 'brake_mms_01_karacing_caliper_clearance');
    auto  = load_mms_scenario(fullfile(dd,'ev_powertrain_mms.json'), 'auto_mms_01_electric_racing_vehicle');

    % scenario, symbol, expected model id, expected name keyword
    cases = {
        brake, 'w_pad',  'M3', 'Assembly'
        brake, 'd_disc', 'M1', 'Disc'
        brake, 'c_max',  'M4', 'Requirements'
        auto,  'T_motor','M1', 'Thermal'
        auto,  'P_useful','M3','Powertrain'
        auto,  'K_min',  'M6', 'Requirements'
    };
    for i = 1:size(cases,1)
        scen = cases{i,1}; sym = cases{i,2}; wantId = cases{i,3}; wantKw = cases{i,4};
        try
            m = model_of(scen, sym);
            ok = isstruct(m) && isfield(m,'id') && isfield(m,'name') && isfield(m,'index') ...
                 && strcmp(m.id, wantId) && contains(m.name, wantKw);
            [npass,nfail] = tally(ok, npass, nfail, sprintf('%s -> model %s (%s)', sym, wantId, wantKw));
        catch e
            fprintf('   capability absent: %s\n', e.message);
            [npass,nfail] = tally(false, npass, nfail, sprintf('%s -> model %s (%s)', sym, wantId, wantKw));
        end
    end

    fprintf('---- model_of: %d passed, %d failed ----\n', npass, nfail);
end

function [np,nf] = tally(ok, np, nf, name)
    if ok, np = np+1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf+1; fprintf('   [FAIL] %s\n', name); end
end
