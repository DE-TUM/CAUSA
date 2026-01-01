function [npass, nfail] = test_fixed_value_label()
%TEST_FIXED_VALUE_LABEL  OD2 decision 2 guard (eval_fix/od2/PREREG.md §1.6).
%   (1) A text-label fixed_value LOADS (no raise at load); the element is
%       marked non_numeric and keeps its label (amendment O2: CORA rejects a
%       NaN centre; a placeholder centre is stored, never read). (1b) its r_e
%       from delivered_extent is NaN.
%   (2) Used only by a guarded UPR, the scenario runs.
%   (3) Read by a numeric relation (y = 2*mode), the run raises
%       mmscore:dispatch:nonNumericOperand -- no substitute value.

    npass = 0; nfail = 0;
    fprintf('============ TEST: text-label fixed_value ============\n');
    D = fullfile(causa_root(), 'subjects', 'fixtures', 'data');

    % (1)
    id1 = ''; sc = [];
    try
        sc = load_mms_scenario(fullfile(D, 'fixed_value_label_guard.json'), 'fixture_fixed_value_label_guard');
    catch ME, id1 = ME.identifier; end
    ok1 = isempty(id1);
    if ok1
        k = find(strcmp(sc.symbols, 'mode'));
        u = sc.uncertainties(k);
        ok1 = isfield(u, 'non_numeric') && u.non_numeric && strcmp(u.label, 'label_a');
    end
    [npass, nfail] = check(ok1, sprintf('(1) label loads as non_numeric (load error: "%s")', id1), npass, nfail);

    % (2) -- and (1b): the label element's r_e is undefined (amendment O2)
    id2 = ''; r1b = 0;
    try
        res2 = mmscore.prop.runScenario(fullfile(D, 'fixed_value_label_guard.json'), 'fixture_fixed_value_label_guard', ...
            struct('verbose', false, 'stop_on_error', true, 'scoping_rule', scoping_rule({})));
        r1b = delivered_extent(res2, 'mode');
    catch ME, id2 = ME.identifier; end
    [npass, nfail] = check(isempty(id2), sprintf('(2) guard-only use runs (error: "%s")', id2), npass, nfail);
    [npass, nfail] = check(isnan(r1b), sprintf('(1b) delivered_extent of the label element = %g (expect NaN)', r1b), npass, nfail);

    % (3)
    id3 = '';
    try
        mmscore.prop.runScenario(fullfile(D, 'fixed_value_label_numeric.json'), 'fixture_fixed_value_label_numeric', ...
            struct('verbose', false, 'stop_on_error', true, 'scoping_rule', scoping_rule({})));
    catch ME, id3 = ME.identifier;
        if isempty(id3) || ~strcmp(id3, 'mmscore:dispatch:nonNumericOperand')
            c = ME.cause;                % runScenario may wrap the dispatch error
            for i = 1:numel(c), if strcmp(c{i}.identifier, 'mmscore:dispatch:nonNumericOperand'), id3 = c{i}.identifier; end, end
        end
    end
    [npass, nfail] = check(strcmp(id3, 'mmscore:dispatch:nonNumericOperand'), ...
        sprintf('(3) numeric use raises (got "%s")', id3), npass, nfail);

    fprintf('--- test_fixed_value_label: %d passed, %d failed ---\n', npass, nfail);
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s\n', msg); end
end
