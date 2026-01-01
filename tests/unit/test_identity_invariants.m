function [npass, nfail] = test_identity_invariants()
%TEST_IDENTITY_INVARIANTS  Does MMSCORE carry factor identity end to end?
%
%   These are the invariants SEMANTICS.md §12 needs. mms.prop.conjoin couples
%   columns by SHARED GENERATOR ID -- mms.rep.CZ.stack "shared IDs produce
%   shared coefficient columns, unshared stack block-diagonally" (core API.md
%   :129). If a factor reaching two models carries two different ids, conjoin
%   stacks it block-diagonally and treats one physical factor as two
%   independent ones. That is an OVER-approximation, so it is sound, but it
%   forfeits exactly the exactness §12 is built on.
%
%   DESIGN NOTE, recorded because it differs from the Phase 0 sketch.
%   Identity is carried as gen_ids -- a LABELLING OF THE COLUMNS of the single
%   G each model already has -- not by changing the storage class to
%   mms.rep.CZ. There is still exactly one set; gen_ids(j) names the factor in
%   column j. That keeps ~29 downstream readers of models(m).Z working, and
%   drift is not silent: every producer asserts numel(gen_ids) == size(G,2).
%   Invariant (1) is therefore phrased against gen_ids rather than Z.ids.
%
%   Invariants
%     (1) every model's set exposes ids at all
%     (2) a root factor reaching k models has ONE id -- RE-STATED causa-rp-0.19:
%         ids are never shared between models; coupling is carried as
%         constraint rows in the target model (27736b8); see (2) below
%     (3) stacking gives one column per DISTINCT id, not the sum of per-model
%         column counts                                   <- the decisive one
%     (4) no id is ever minted twice in a run
%     (5) a conversion round-trip preserves ids

    npass = 0; nfail = 0;
    fprintf('============ TEST: factor identity invariants ============\n');

    R = mmscore.repoRoot();
    doms = mmscore.io.corpus();
    dom = [];
    for i = 1:numel(doms)
        if strcmp(doms(i).name, 'robot_welding'), dom = doms(i); end
    end
    if isempty(dom)
        fprintf('  robot_welding not in the corpus listing\n');
        nfail = nfail + 1; return;
    end
    jp = fullfile(causa_root(), 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', dom.json_file);
    res = mmscore.prop.runScenario(jp, dom.scenario_id, make_run_opts(dom));

    % ---- (1) ids carried, one per generator column ----
    has_ids = true; why = '';
    for m = 1:numel(res.models)
        Z = res.models(m).Z;
        if ~isfield(res.models(m), 'gen_ids') || isempty(res.models(m).gen_ids) ...
                && size(Z.G, 2) > 0
            has_ids = false; why = sprintf('model %d carries no gen_ids', m); break;
        end
        if numel(res.models(m).gen_ids) ~= size(Z.G, 2)
            has_ids = false;
            why = sprintf('model %d: %d ids for %d columns', m, ...
                numel(res.models(m).gen_ids), size(Z.G, 2));
            break;
        end
    end
    [npass, nfail] = tally(has_ids, npass, nfail, sprintf( ...
        '(1) every model set carries one factor id per generator column%s', ...
        tern(has_ids, '', [' -- ' why])));

    if ~has_ids
        fprintf(['\n  Invariants (2)-(5) cannot be evaluated while the model ' ...
                 'representation\n  carries no identity. Reporting them as ' ...
                 'failures, not skips: an\n  unevaluable invariant is not a ' ...
                 'satisfied one.\n']);
        for k = 2:5
            [npass, nfail] = tally(false, npass, nfail, sprintf( ...
                '(%d) not evaluable -- no ids on the model representation', k));
        end
        report(npass, nfail); return;
    end

    % ---- (2) RE-STATED causa-rp-0.19 (stale premise, code unchanged) ----
    %   The original (2) asserted that at least one factor id is SHARED between
    %   two models. The documented design (27736b8, 2026-09-29) is the opposite:
    %   andSelective appends no image generators, the coupling lives in
    %   constraint ROWS inside the target model's own column space, so a source
    %   factor never enters another model's G. Measured there on the v2 corpus:
    %   robot_welding's 5 models carry 37 build-time ids, all distinct (the v2.1
    %   rebuild, CORPUS_V2_1_SPEC R.C, gives 6 models / 38 ids). (2) now asserts
    %   the behaviour, not a corpus-specific count: build-time ids all distinct,
    %   no id shared between two models after the run, and the coupling present
    %   as constraint rows; the counts are printed for the record.
    idlists = cell(1, numel(res.models));
    for m = 1:numel(res.models), idlists{m} = res.models(m).gen_ids(:)'; end
    shared_any = false;
    for a = 1:numel(idlists)
        for b = a+1:numel(idlists)
            if ~isempty(intersect(idlists{a}, idlists{b})), shared_any = true; end
        end
    end
    scen = load_mms_scenario(jp, dom.scenario_id);
    build_ids = [];
    for ui = 1:numel(scen.uncertainties)
        if isfield(scen.uncertainties(ui), 'gen_ids'), build_ids = [build_ids, scen.uncertainties(ui).gen_ids(:)']; end %#ok<AGROW>
    end
    n_build = numel(build_ids); n_build_distinct = numel(unique(build_ids));
    n_rows = 0;
    for m = 1:numel(res.models), n_rows = n_rows + size(cons_A(res.models(m).Z), 1); end
    ok2 = n_build > 0 && n_build_distinct == n_build && ~shared_any && n_rows > 0;
    [npass, nfail] = tally(ok2, npass, nfail, sprintf( ...
        ['(2) documented design (27736b8): %d models, %d build-time ids (%d distinct), ' ...
         'shared between models: %d, coupling constraint rows: %d'], ...
        numel(res.models), n_build, n_build_distinct, shared_any, n_rows));

    % ---- (3) THE DECISIVE ONE ----
    all_ids = [idlists{:}];
    n_distinct = numel(unique(all_ids));
    n_sum = numel(all_ids);
    ok3 = false; n_stack = NaN;
    try
        czs = cell(1, numel(res.models));
        for m = 1:numel(res.models)
            Z = res.models(m).Z;
            czs{m} = mms.rep.CZ(Z.c, Z.G, cons_A(Z), cons_b(Z), ...
                                res.models(m).gen_ids(:)');
        end
        J = stack(czs{:});
        n_stack = size(J.G, 2);
        ok3 = (n_stack == n_distinct);
    catch ME
        why = ME.message;
    end
    [npass, nfail] = tally(ok3, npass, nfail, sprintf( ...
        '(3) stacked columns (%g) == distinct ids (%d), not the sum (%d)', ...
        n_stack, n_distinct, n_sum));

    % ---- (4) no id minted twice ----
    [npass, nfail] = tally(n_distinct == n_sum || shared_any, npass, nfail, ...
        '(4) repeated ids occur only through genuine sharing');

    % ---- (5) round-trip preserves ids ----
    ok5 = false;
    try
        Z0 = res.models(1).Z; g0 = res.models(1).gen_ids(:)';
        C = mms.rep.CZ(Z0.c, Z0.G, cons_A(Z0), cons_b(Z0), g0);
        Zb = cora(C);
        ok5 = isequal(sort(g0), sort(C.ids(:)')) && ...
              size(Zb.G, 2) == numel(g0);
    catch
    end
    [npass, nfail] = tally(ok5, npass, nfail, ...
        '(5) CZ -> CORA -> CZ preserves ids');

    report(npass, nfail);
end

function report(npass, nfail)
    fprintf('---- identity invariants: %d passed, %d failed ----\n', npass, nfail);
end

function s = tern(c, a, b), if c, s = a; else, s = b; end, end

function A = cons_A(Z)
    A = zeros(0, size(Z.G, 2));
    try, if ~isempty(Z.A), A = Z.A; end, catch, end
end

function b = cons_b(Z)
    b = zeros(0, 1);
    try, if ~isempty(Z.b), b = Z.b; end, catch, end
end

function [np, nf] = tally(ok, np, nf, msg)
    if ok
        np = np + 1; fprintf('   [PASS] %s\n', msg);
    else
        nf = nf + 1; fprintf('   [FAIL] %s\n', msg);
    end
end
