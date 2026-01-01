function [npass, nfail] = test_block_reason_source_specific()
%TEST_BLOCK_REASON_SOURCE_SPECIFIC  The blocked edge must explain ITSELF.
%
%   check_allowed is keyed on (source, target) when the rule was built with
%   source_specific (resolve_scoping_predicate.m:34-42). block_reason must be
%   given the same key, or it resolves no predicate, falls through to the
%   E_free/epsilon branch, and reports kind = 'unknown' for an edge that was
%   in fact blocked by a composed rule.
%
%   SEAMS passes it (instrumentation/propagation_wrapper.m:40).
%   mmscore.prop.runScenario dropped it; fixed at runScenario.m:177.
%
%   (a) UNIT, 4-arg: block_reason resolves the source_specific predicate.
%   (b) UNIT, 3-arg: it cannot — this is the defect, asserted so the fix
%       cannot be silently reverted.
%   (c) END-TO-END: a source_specific rule that blocks a real corpus edge
%       produces an event whose block_reason names the composed rule, not
%       'unknown', and carries the per-child evaluation tree.
%   (d) The non-matching source into the SAME target. Updated causa-rp-0.19
%       (stale expectation): under OD2 §1.3 / B3 (2026-10-01, after this test)
%       a source_specific entry naming a non-root makes the rule malformed, and
%       d_disc is not a root (fed by d_disc_cold, d_growth), so check_allowed
%       blocks EVERY edge into g_bridge. (d) now asserts that the non-matching
%       source is blocked too, instead of propagating.

    npass = 0; nfail = 0;
    fprintf('==================== TEST: block_reason source key ====================\n');

    % Rule: into g_bridge, demand uncertainty-free FROM d_disc only.
    % w_pad has no entry, so it falls through to the E_free/epsilon gate.
    mkS = @() scoping_rule({}, Inf, struct( ...
        'g_bridge', source_specific('d_disc', uncertainty_free())));
    G = [0.5 0.3];                                   % nonzero -> uncertainty_free fails

    % ---- (a) 4-arg resolves the composed rule ----
    try
        r4 = block_reason('g_bridge', mkS(), G, 'd_disc');
        ok = strcmp(r4.kind, 'composed_rule') ...
             && isfield(r4, 'rule_evaluation') ...
             && isfield(r4.rule_evaluation, 'passed') ...
             && ~r4.rule_evaluation.passed ...
             && strcmp(r4.source_id, 'd_disc');
        [npass,nfail] = tally(ok, npass, nfail, ...
            '(a) 4-arg block_reason resolves the source_specific predicate');
        if ok, fprintf('        kind=%s  msg=%s\n', r4.kind, r4.rule_evaluation.message); end
    catch e
        [npass,nfail] = tally(false, npass, nfail, ...
            sprintf('(a) 4-arg block_reason (ERROR: %s)', e.message));
    end

    % ---- (b) 3-arg cannot: the defect, pinned ----
    try
        r3 = block_reason('g_bridge', mkS(), G);
        ok = ~strcmp(r3.kind, 'composed_rule');      % cannot resolve without the key
        [npass,nfail] = tally(ok, npass, nfail, ...
            '(b) 3-arg block_reason cannot resolve it (defect pinned, kind ~= composed_rule)');
    catch e
        [npass,nfail] = tally(false, npass, nfail, ...
            sprintf('(b) 3-arg block_reason (ERROR: %s)', e.message));
    end

    % ---- (c)/(d) end-to-end through runScenario ----
    try
        jp  = fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', ...
                       'brake_caliper_clearance_mms.json');
        sid = 'brake_mms_01_karacing_caliper_clearance';
        ro  = struct('verbose', false, 'stop_on_error', false, ...
                     'scoping_rule', mkS(), ...
                     'forward_symbol', 'd_disc', 'query_symbol', 'c_min');
        res = mmscore.prop.runScenario(jp, sid, ro);

        blocked_from_d_disc = {};
        other_into_g_bridge = 0; other_blocked = 0;
        for k = 1:numel(res.graph.edges)
            e = res.graph.edges{k};
            if ~strcmp(e.target_id, 'g_bridge'), continue; end
            if strcmp(e.source_id, 'd_disc') && e.blocked
                blocked_from_d_disc{end+1} = e; %#ok<AGROW>
            elseif ~strcmp(e.source_id, 'd_disc') && ~e.blocked
                other_into_g_bridge = other_into_g_bridge + 1;
            elseif ~strcmp(e.source_id, 'd_disc') && e.blocked
                other_blocked = other_blocked + 1;
            end
        end

        okLive = ~isempty(blocked_from_d_disc);
        [npass,nfail] = tally(okLive, npass, nfail, ...
            sprintf('(c0) control is live: d_disc->g_bridge is blocked (%d edge(s))', ...
                    numel(blocked_from_d_disc)));

        if okLive
            br = blocked_from_d_disc{1}.block_reason;
            okC = isstruct(br) && isfield(br, 'kind') ...
                  && strcmp(br.kind, 'composed_rule') ...
                  && isfield(br, 'rule_evaluation') ...
                  && isfield(br.rule_evaluation, 'passed') ...
                  && ~br.rule_evaluation.passed;
            [npass,nfail] = tally(okC, npass, nfail, ...
                '(c) blocked edge reports kind=composed_rule with its evaluation tree');
            if isfield(br, 'kind')
                fprintf('        kind=%s  source_id=''%s''\n', br.kind, str_or(br, 'source_id'));
            end
        else
            [npass,nfail] = tally(false, npass, nfail, ...
                '(c) blocked edge reports kind=composed_rule with its evaluation tree');
        end

        [npass,nfail] = tally(other_into_g_bridge == 0 && other_blocked > 0, npass, nfail, ...
            sprintf('(d) OD2 B3: malformed rule blocks the non-matching source into g_bridge too (%d blocked, %d propagate)', ...
                    other_blocked, other_into_g_bridge));
    catch e
        fprintf('   end-to-end ERROR: %s\n', e.message);
        [npass,nfail] = tally(false, npass, nfail, '(c) end-to-end block_reason');
        [npass,nfail] = tally(false, npass, nfail, '(d) OD2 B3: non-matching source blocked');
    end

    fprintf('---- block_reason source key: %d passed, %d failed ----\n', npass, nfail);
end


function s = str_or(st, f)
    if isfield(st, f) && ischar(st.(f)), s = st.(f); else, s = ''; end
end

function [np,nf] = tally(ok, np, nf, name)
    if ok, np = np+1; fprintf('   [PASS] %s\n', name);
    else,  nf = nf+1; fprintf('   [FAIL] %s\n', name); end
end
