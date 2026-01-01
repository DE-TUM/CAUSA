function S = compute(scenario, opts)
%COMPUTE  Every element's state under the amended SEMANTICS.md §12.
%
%   S = mmscore.state.compute(SCENARIO)
%   S = mmscore.state.compute(SCENARIO, OPTS)
%
%   SCENARIO is what load_mms_scenario returns. Design and pre-registration:
%   eval_fix/phase2/DESIGN.md (steps S0-S8 are cited below).
%
%   For each element e (S.el(i), in scenario symbol order):
%     D_e  the arriving set: the exact image of the declared source sets
%          (their own (A,b) rows and the declared correlation rows included)
%          through every physical equation over Anc(e) u {e}, imposed jointly;
%          intermediates and e are free, no intermediate band enters
%          [12.1-D1..D3]; one factor per non-linear relation [12.1-L1..L3].
%     B_e  D_e n L_e, L_e the value limits declared on e (spec-bound rule
%          edges, half-lines intersected); a declared band is never L_e
%          (SEMANTICS 12.1, third amendment, approved 2026-10-01).
%   Rule edges (operator <= / >=) never enter a system [12.3]; a spec bound
%   passes D, B (and so r, rho, a(s)) through from the bounded quantity
%   (decision OQ-3/4, 2026-10-01).
%
%   An undefined or empty set is [] with a status and reasons, never a number
%   (DESIGN.md §2.3). Read widths through mmscore.state.hw, which throws on
%   anything that is not 'ok'.
%
%   OPTS (optional): .export_lp  (default false) record every LP instance
%                    .opt_method taylm bounding method (default 'bnb', DESIGN.md 8)
%                    .tau        remainder safety inflation, relative (default
%                                1e-12, pre-registered, DESIGN.md §7.4)

    if nargin < 2, opts = struct(); end
    if ~isfield(opts, 'export_lp'), opts.export_lp = false; end
    if ~isfield(opts, 'tau'), opts.tau = 1e-12; end
    if ~isfield(opts, 'opt_method'), opts.opt_method = 'bnb'; end   % DESIGN.md 8, A-B

    syms = scenario.symbols(:)';
    n = numel(syms);
    idx = containers.Map(syms, num2cell(1:n));

    % ---- S0: declared sets, in global factor columns -----------------------
    U = scenario.uncertainties;
    ctr = zeros(1, n); Gcols = cell(1, n); Gval = cell(1, n);
    Aown = cell(1, n); bown = cell(1, n); hasBand = false(1, n);
    P_src = 0;
    for u = 1:numel(U)
        i = U(u).global_row;
        ctr(i) = U(u).Z.c(i);
        cr = U(u).generator_columns;
        if ~isempty(cr) && cr(2) >= cr(1)
            Gcols{i} = cr(1):cr(2);
            Gval{i} = full(U(u).Z.G(i, :));
            hasBand(i) = true;
            P_src = max(P_src, cr(2));
            if ~isempty(U(u).Z.A)
                A = full(U(u).Z.A); b = full(U(u).Z.b(:));
                keep = any(A ~= 0, 2) | b ~= 0;
                Aown{i} = A(keep, :); bown{i} = b(keep);
            end
        else
            Gcols{i} = zeros(1, 0); Gval{i} = zeros(1, 0);
        end
    end
    corrA = zeros(0, P_src); corrb = zeros(0, 1);
    if isfield(scenario, 'correlation_rows') && ~isempty(scenario.correlation_rows) ...
            && ~isempty(scenario.correlation_rows.A)
        corrA = full(scenario.correlation_rows.A);
        corrb = full(scenario.correlation_rows.b(:));
        if size(corrA, 2) < P_src, corrA(:, end+1:P_src) = 0; end
    end

    % ---- S1/S2: physical equations and rule edges --------------------------
    eqs = equation_table(scenario, syms, idx, ctr);
    boundOf = cell(1, n);                          % bound -> its bounded element(s)
    for r = 1:numel(scenario.relations)
        rel = scenario.relations(r);
        if any(strcmp(rel.operator, {'<=', '>='}))
            t = idx(rel.target_symbol);
            boundOf{t}{end+1} = rel.source_symbol;
        end
    end
    % value limits (SEMANTICS 12.1, third amendment, approved 2026-10-01): every
    % spec-bound rule edge with e on the bounded side; op is read as e op bound
    limitsOf = cell(1, n);
    for r = 1:numel(scenario.relations)
        rel = scenario.relations(r);
        if any(strcmp(rel.operator, {'<=', '>='}))
            s = idx(rel.source_symbol);
            limitsOf{s}(end+1).op = rel.operator; %#ok<AGROW>
            limitsOf{s}(end).bound = idx(rel.target_symbol);
        end
    end
    eqOf = cell(1, n);
    for q = 1:numel(eqs), eqOf{eqs(q).t}(end+1) = q; end
    % SEMANTICS 12.9 (approved 2026-10-01): one designated defining relation per
    % element, declared by "defining": true on its relations. Two marked
    % equations for one element refuse the scenario; several equations and none
    % marked leave the contributions undefined (designation_missing). The
    % designated equation supplies the form (it is the pivot); the others stay
    % as constraint rows. D, B, r, rho do not depend on it.
    designation = repmat({'single'}, 1, n);
    for i = 1:n
        if numel(eqOf{i}) > 1
            [~, o] = sort({eqs(eqOf{i}).key}); eqOf{i} = eqOf{i}(o);
            mk = eqOf{i}([eqs(eqOf{i}).defining]);
            if numel(mk) > 1
                error('mmscore:state:twoDesignations', ...
                    'element "%s": %d equations are marked "defining": true (SEMANTICS 12.9)', ...
                    syms{i}, numel(mk));
            elseif numel(mk) == 1
                eqOf{i} = [mk, eqOf{i}(eqOf{i} ~= mk)];
                designation{i} = 'declared';
            else
                designation{i} = 'missing';
            end
        elseif numel(eqOf{i}) == 1 && eqs(eqOf{i}).defining
            designation{i} = 'declared';
        end
    end

    % one lambda column per non-linear equation, after the source columns
    nl = find(strcmp({eqs.cls}, 'nonlinear'));
    P = P_src + numel(nl);
    lamCol = zeros(1, numel(eqs)); lamCol(nl) = P_src + (1:numel(nl));
    owner = repmat({''}, 1, P);
    for i = 1:n, owner(Gcols{i}) = syms(i); end
    for q = nl, owner{lamCol(q)} = ['lambda:' eqs(q).key]; end

    % ---- S3: order, cycles refused [12.5] ----------------------------------
    preds = cell(1, n);
    for q = 1:numel(eqs)
        preds{eqs(q).t} = [preds{eqs(q).t}, eqs(q).inputs];
    end
    for i = 1:n
        for k = 1:numel(boundOf{i}), preds{i}(end+1) = idx(boundOf{i}{k}); end
        preds{i} = reshape(unique(preds{i}), 1, []);  % row; a self-loop stays: refused below
    end
    [order, cyc] = topo_order(preds, n);

    % ---- per-element records ------------------------------------------------
    blank = struct('symbol', '', 'kind', '', 'D', [], 'D_status', 'undefined', ...
        'B', [], 'B_status', 'undefined', 'reasons', {{}}, 'anc', {{}}, ...
        'lambda', struct([]), 'lp', struct([]), 'passthrough_of', '', ...
        'n_cancelled', 0, 'detail', '', 'band_is_derived', false, 'designation', 'single', 'flags', {{}});
    el = repmat(blank, 1, n);
    form = repmat(struct('ok', false, 'g', sparse(1, P), 'k', 0, 'Mg', sparse(1, P), 'Mk', 0), 1, n);
    extraR = cell(1, n); extraRhs = cell(1, n);     % joint-equation rows of each target
    anc = cell(1, n);
    for i = 1:n, el(i).symbol = syms{i}; el(i).designation = designation{i}; end
    % OQ-12 (open): flag every L_e that is a band the corpus classifies as
    % 'derived' (an estimate of a computed quantity, SEMANTICS 12.1), so each
    % reported rho_e shows which interpretation it rests on
    cat = band_categories(scenario, syms);
    for i = 1:n, el(i).band_is_derived = hasBand(i) && strcmp(cat{i}, 'derived'); end

    for i = cyc
        el(i).kind = kind_of(i, eqOf, boundOf, hasBand);
        el(i) = set_undef(el(i), 'cycle');
    end

    for i = order
        e = el(i);
        e.kind = kind_of(i, eqOf, boundOf, hasBand);
        % ancestors over the physical graph only (rule edges excluded, [12.3])
        a = [];
        for q = eqOf{i}
            for u = eqs(q).inputs, a = [a, u, anc{u}]; end %#ok<AGROW>
        end
        anc{i} = reshape(unique(a), 1, []);
        e.anc = syms(anc{i});

        switch e.kind
            case 'spec_bound'
                if ~isempty(eqOf{i})
                    e = set_undef(e, 'ambiguous_bound');
                elseif numel(boundOf{i}) > 1
                    e = set_undef(e, 'multi_edge_bound');
                else
                    j = idx(boundOf{i}{1});
                    src = el(j);
                    e.D = src.D; e.D_status = src.D_status;
                    e.B = src.B; e.B_status = src.B_status;
                    e.reasons = src.reasons; e.lambda = src.lambda; e.anc = src.anc;
                    e.passthrough_of = syms{j};
                    e.band_is_derived = src.band_is_derived;
                    e.designation = src.designation;
                    form(i) = form(j); anc{i} = [anc{j}, j];
                    extraR{i} = zeros(0, P); extraRhs{i} = zeros(0, 1);
                end

            case 'root_fixed'
                form(i) = const_form(ctr(i), P);
                e.D = [ctr(i), ctr(i)]; e.D_status = 'ok';
                e = retained_B(e, i);                       % roots: same rule (3a40646)

            case 'root_band'
                f = const_form(ctr(i), P);
                f.g(Gcols{i}) = Gval{i}; f.Mg(Gcols{i}) = abs(Gval{i});
                form(i) = f;
                [R, rhs] = source_rows(f.g, zeros(0, P), zeros(0, 1));
                [lo, hi, st, lp] = mmscore.state.xiRange(f.g, f.k, R, rhs, opts.export_lp);
                e = set_set(e, 'D', lo, hi, st); e.lp = lp;
                e = retained_B(e, i);                       % roots: same rule (3a40646)

            case 'target'
                [e, form(i), extraR{i}, extraRhs{i}, lamRec, ok] = build_target(e, i);
                e.lambda = lamRec;
                if ok
                    R = vertcat(extraR{[anc{i}, i]});
                    rhs = vertcat(extraRhs{[anc{i}, i]});
                    [R, rhs] = source_rows(form(i).g, R, rhs);
                    [lo, hi, st, lp] = mmscore.state.xiRange(form(i).g, form(i).k, R, rhs, opts.export_lp);
                    e = set_set(e, 'D', lo, hi, st); e.lp = lp;
                    e = retained_B(e, i);
                end
        end
        el(i) = e;
    end

    S = struct('symbols', {syms}, 'el', {el}, 'form', {form}, 'extraR', {extraR}, ...
        'extraRhs', {extraRhs}, 'anc', {anc}, 'owner', {owner}, 'P', P, ...
        'P_src', P_src, 'corrA', corrA, 'corrb', corrb, 'Aown', {Aown}, ...
        'bown', {bown}, 'Gcols', {Gcols}, 'eqs', {eqs}, 'opts', opts, ...
        'scenario_id', scenario_id_of(scenario));

    % ======================================================================
    function [e, f, Rx, Rrhs, lamRec, ok] = build_target(e, i)
        Rx = zeros(0, P); Rrhs = zeros(0, 1); lamRec = struct([]); ok = false;
        f = form(i);
        forms = {};
        for q = eqOf{i}
            E = eqs(q);
            if ~strcmp(E.cls, 'affine') && ~strcmp(E.cls, 'nonlinear')
                e = set_undef(e, E.cls); return;          % unknown_gain, unresolved_name, ...
            end
            for u = E.inputs                               % OD2: undefined propagates
                if ~form(u).ok
                    e = set_undef(e, ['upstream_undefined:' syms{u}]); return;
                end
            end
            if isfield(E, 'flag') && ~isempty(E.flag)      % provenance flag (affine_declared_over_nonlinear)
                e.flags{end+1} = [E.flag ':' E.key];
            end
            if strcmp(E.cls, 'affine')                     % [12.1-D3], fields or symbolic
                g = sparse(1, P); Mg = sparse(1, P); k = E.offset; Mk = abs(E.offset);
                for jj = 1:numel(E.inputs)
                    u = E.inputs(jj); a = E.coeff(jj);
                    g = g + a * form(u).g;  Mg = Mg + abs(a) * form(u).Mg;
                    k = k + a * form(u).k;  Mk = Mk + abs(a) * form(u).Mk;
                end
            else                                           % S7, [12.1-L1..L3]
                H = zeros(numel(E.inputs), 2);
                for jj = 1:numel(E.inputs)
                    u = E.inputs(jj);
                    if ~strcmp(el(u).D_status, 'ok')       % hull of the inputs' D sets
                        if strcmp(el(u).D_status, 'empty')
                            e = set_set(e, 'D', [], [], 'empty'); e.reasons{end+1} = ['input_empty:' syms{u}];
                            e.B = []; e.B_status = 'empty'; return;
                        end
                        e = set_undef(e, ['upstream_undefined:' syms{u}]); return;
                    end
                    H(jj, :) = el(u).D;
                end
                E.opt_method = opts.opt_method;
                if ~isempty(regexp(E.rhs_safe, '(?<![A-Za-z0-9_])(min|max)\s*\(', 'once'))
                    % CORA's Taylor model has no min/max: a rigorous outward-rounded
                    % interval bound of g - linear over the hull (user rule 2026-10-01)
                    [tm, why] = mmscore.state.intervalRemainder(E, H, opts.tau);
                else
                    [tm, why] = mmscore.state.taylorRemainder(E, H, syms, ctr, opts.tau);
                end
                if ~isempty(why)
                    e = set_undef(e, why);
                    if isfield(tm, 'error'), e.detail = tm.error; end   % CORA's own message, unmapped
                    return;
                end
                g = sparse(1, P); Mg = sparse(1, P);
                k = tm.g_c + tm.shift; Mk = abs(tm.g_c) + abs(tm.shift);
                for jj = 1:numel(E.inputs)
                    u = E.inputs(jj); a = tm.grad(jj);
                    if a == 0, continue; end
                    g = g + a * form(u).g;  Mg = Mg + abs(a) * form(u).Mg;
                    k = k + a * (form(u).k - tm.centre(jj));
                    Mk = Mk + abs(a) * (form(u).Mk + abs(tm.centre(jj)));
                end
                g(lamCol(q)) = tm.factor; Mg(lamCol(q)) = tm.factor;
                tm.eq_key = E.key; tm.target = syms{i}; tm.lambda_col = lamCol(q);
                tm.inputs = syms(E.inputs);
                if isempty(lamRec), lamRec = tm; else, lamRec(end+1) = tm; end %#ok<AGROW>
            end
            [g, Mg, nc] = cancel(g, Mg);
            e.n_cancelled = e.n_cancelled + nc;
            forms{end+1} = struct('ok', true, 'g', g, 'k', k, 'Mg', Mg, 'Mk', Mk); %#ok<AGROW>
        end
        % upstream lambda records, so the element lists every factor it carries
        for u = anc{i}
            if ~isempty(el(u).lambda) && strcmp(el(u).kind, 'target')
                for L = el(u).lambda
                    if isempty(lamRec) || ~any(strcmp({lamRec.eq_key}, L.eq_key))
                        if isempty(lamRec), lamRec = L; else, lamRec(end+1) = L; end %#ok<AGROW>
                    end
                end
            end
        end
        % pivot = the first equation (by key); every further one is a row over xi
        f = forms{1};
        for m = 2:numel(forms)
            h = forms{m};
            rg = f.g - h.g; rM = f.Mg + h.Mg;
            [rg, ~, nc] = cancel(rg, rM);
            e.n_cancelled = e.n_cancelled + nc;
            r = h.k - f.k; Mr = f.Mk + h.Mk;
            if nnz(rg) == 0
                if abs(r) <= 1e-9 * max(1, Mr) && abs(r) <= 1e-6 * Mr + 1e-15
                    continue;                              % PREREG A1: a vacuous row
                end
                e = set_set(e, 'D', [], [], 'empty');
                e.reasons{end+1} = 'contradictory_equations';
                e.B = []; e.B_status = 'empty'; return;
            end
            Rx = [Rx; full(rg)]; Rrhs = [Rrhs; r]; %#ok<AGROW>
        end
        ok = true;
    end

    function [R, rhs] = source_rows(g, R, rhs)
        % The declared constraint rows the system implies: every correlation
        % row (OQ-2 principle: no extra closure step, no dropped row) and the
        % own (A,b) rows of every source whose columns appear [12.1-D1].
        R = [R; corrA, zeros(size(corrA, 1), P - P_src)];
        rhs = [rhs; corrb];
        used = find(g ~= 0 | any(R ~= 0, 1));
        for s = 1:n
            if isempty(Aown{s}) || ~any(ismember(Gcols{s}, used)), continue; end
            blk = zeros(size(Aown{s}, 1), P);
            blk(:, Gcols{s}) = Aown{s};
            R = [R; blk]; rhs = [rhs; bown{s}]; %#ok<AGROW>
        end
        keep = any(R ~= 0, 2);
        if any(~keep & rhs ~= 0)
            error('mmscore:state:badRow', 'a declared constraint row is 0 = %g', rhs(find(~keep & rhs ~= 0, 1)));
        end
        R = R(keep, :); rhs = rhs(keep);
    end

    function e = retained_B(e, i)
        % B_e = D_e n L_e, rho_e = hw(B_e) (SEMANTICS 12.1, third amendment).
        % L_e: the value limits on e (half-lines, intersected); a declared band is
        % never L_e. e's variable is one coordinate, so the LP with the limits as
        % bounds on it is exactly the interval intersection with the projection D_e.
        if ~strcmp(e.D_status, 'ok')
            e.B = []; e.B_status = e.D_status; return;
        end
        lims = limitsOf{i};
        if isempty(lims)
            e.B = []; e.B_status = 'undefined'; e.reasons{end+1} = 'no_specification'; return;
        end
        lo = -inf; hi = inf;
        for k = 1:numel(lims)
            b = lims(k).bound;
            % a fixed value, or a ROOT whose declared set has zero width (the
            % converter's rule 3, user decision 2026-10-01: CoCoME RT_max)
            fixedb = (~hasBand(b) && strcmp(U(find([U.global_row] == b, 1)).uncertainty_type, 'fixed_value')) ...
                || (hasBand(b) && isempty(eqOf{b}) && all(Gval{b} == 0));
            if ~fixedb
                e.B = []; e.B_status = 'undefined'; e.reasons{end+1} = 'limit_not_fixed'; return;
            end
            if strcmp(lims(k).op, '<='), hi = min(hi, ctr(b)); else, lo = max(lo, ctr(b)); end
        end
        blo = max(e.D(1), lo); bhi = min(e.D(2), hi);
        if blo > bhi
            e.B = []; e.B_status = 'empty'; e.reasons{end+1} = 'empty_retained';   % a finding
        else
            e.B = [blo, bhi]; e.B_status = 'ok';
        end
    end
end

% ========================================================================== helpers
function k = kind_of(i, eqOf, boundOf, hasBand)
    if ~isempty(boundOf{i}), k = 'spec_bound';
    elseif ~isempty(eqOf{i}), k = 'target';
    elseif hasBand(i), k = 'root_band';
    else, k = 'root_fixed';
    end
end

function f = const_form(v, P)
    f = struct('ok', true, 'g', sparse(1, P), 'k', v, 'Mg', sparse(1, P), 'Mk', abs(v));
end

function [g, Mg, nc] = cancel(g, Mg)
%CANCEL  PREREG amendment A2: |a| <= 8*eps*M counts as cancelled (logged).
    z = g ~= 0 & abs(g) <= 8 * eps * Mg;
    nc = nnz(z);
    g(z) = 0;
end

function e = set_undef(e, why)
    e.D = []; e.D_status = 'undefined'; e.B = []; e.B_status = 'undefined';
    e.reasons{end+1} = why;
end

function e = set_set(e, which, lo, hi, st)
    if strcmp(st, 'ok')
        e.(which) = [lo, hi]; e.([which '_status']) = 'ok';
    else
        e.(which) = [];
        if strcmp(st, 'empty'), e.([which '_status']) = 'empty';
        else, e.([which '_status']) = 'undefined'; e.reasons{end+1} = st; end
    end
end

function [order, cyc] = topo_order(preds, n)
%TOPO_ORDER  Kahn's algorithm, ties by index. Nodes left over are on a cycle
%   or below one: all of them are refused [12.5].
    indeg = cellfun(@numel, preds);
    succ = cell(1, n);
    for i = 1:n
        for p = reshape(preds{i}, 1, []), succ{p}(end+1) = i; end
    end
    order = zeros(1, 0); ready = find(indeg == 0);
    while ~isempty(ready)
        i = min(ready); ready(ready == i) = [];
        order(end+1) = i; %#ok<AGROW>
        for s = succ{i}
            indeg(s) = indeg(s) - 1;
            if indeg(s) == 0, ready(end+1) = s; end %#ok<AGROW>
        end
    end
    cyc = setdiff(1:n, order);
end

function ids = defining_ids(scenario)
%DEFINING_IDS  ids of the raw relations that carry "defining": true (SEMANTICS 12.9).
    ids = {};
    if ~isfield(scenario, 'raw') || ~isfield(scenario.raw, 'consistency_relations'), return; end
    rs = scenario.raw.consistency_relations;
    if ~iscell(rs), rs = num2cell(rs); end
    for k = 1:numel(rs)
        r = rs{k};
        if isfield(r, 'defining') && isequal(r.defining, true) && isfield(r, 'id')
            ids{end+1} = char(r.id); %#ok<AGROW>
        end
    end
end

function cat = band_categories(scenario, syms)
%BAND_CATEGORIES  classification.uncertainty_category per symbol, from the raw JSON.
    cat = repmat({''}, 1, numel(syms));
    if ~isfield(scenario, 'raw') || ~isfield(scenario.raw, 'models'), return; end
    ms = scenario.raw.models;
    if ~iscell(ms), ms = num2cell(ms); end
    for m = 1:numel(ms)
        es = ms{m}.elements; if ~iscell(es), es = num2cell(es); end
        for k = 1:numel(es)
            e = es{k};
            if isfield(e, 'classification') && isstruct(e.classification) ...
                    && isfield(e.classification, 'uncertainty_category') && isfield(e, 'symbol')
                j = find(strcmp(syms, e.symbol), 1);
                if ~isempty(j), cat{j} = char(e.classification.uncertainty_category); end
            end
        end
    end
end

function id = scenario_id_of(scenario)
    id = '';
    if isfield(scenario, 'meta') && isfield(scenario.meta, 'scenario_id')
        id = scenario.meta.scenario_id;
    end
end

function eqs = equation_table(scenario, syms, idx, ctr)
%EQUATION_TABLE  S1/S2: one entry per physical equation (target, normalised
%   expression), classified. Coefficients: the full-precision fields when every
%   slot carries them, else the expression, symbolically.
    ids = {scenario.uncertainties.element_id};
    isym = {scenario.uncertainties.symbol};
    keys = {}; eqs = struct('t', {}, 'key', {}, 'expr', {}, 'inputs', {}, ...
        'coeff', {}, 'offset', {}, 'cls', {}, 'rhs_safe', {}, 'ws', {}, 'in_safe', {}, 'defining', {});
    defIds = defining_ids(scenario);
    slots = {};
    for r = 1:numel(scenario.relations)
        rel = scenario.relations(r);
        if any(strcmp(rel.operator, {'<=', '>='})), continue; end      % [12.3]
        ex = strjoin(strsplit(strtrim(rel.expression)), ' ');
        key = sprintf('%s||%s', rel.target_symbol, ex);
        k = find(strcmp(keys, key), 1);
        if isempty(k)
            keys{end+1} = key; k = numel(keys); %#ok<AGROW>
            eqs(k).t = idx(rel.target_symbol); eqs(k).key = key; eqs(k).expr = rel.expression;
            slots{k} = {}; %#ok<AGROW>
        end
        slots{k}{end+1} = rel; %#ok<AGROW>
    end
    for k = 1:numel(eqs)
        sl = [slots{k}{:}];
        inputs = unique(cellfun(@(s) idx(s), {sl.source_symbol}), 'stable');
        eqs(k).inputs = inputs;
        eqs(k).defining = any(ismember({sl.id}, defIds));
        % Affinity is decided by the DECLARED OPERATOR (user rule 2026-10-01, aligned with the
        % main pipeline). operator 'affine' on every slot: affine with the declared
        % coefficients; the text is provenance, classified only to FLAG a nonlinear text
        % (affine_declared_over_nonlinear: exact for the declared model, not an enclosure of the
        % physical relation). Any other operator: the expression decides; a coefficient
        % field on a nonlinear expression is a contradiction and is rejected (wind-cap guard).
        fields = all(arrayfun(@(s) ~isempty(s.affine_coeff) && ~isempty(s.affine_offset), sl));
        opAff = all(strcmp({sl.operator}, 'affine'));
        eqs(k).flag = '';
        if fields && opAff
            cf = zeros(1, numel(inputs)); off = 0;
            for s = sl
                j = find(inputs == idx(s.source_symbol), 1);
                cf(j) = cf(j) + double(s.affine_coeff(1));
                off = off + double(s.affine_offset);
            end
            eqs(k).coeff = cf; eqs(k).offset = off; eqs(k).cls = 'affine';
            try
                c0 = mmscore.state.classifyExpression(eqs(k).expr, syms, ctr, inputs, ids, isym);
            catch
                c0 = 'classifier_error';
            end
            if strcmp(c0, 'nonlinear')
                eqs(k).flag = 'affine_declared_over_nonlinear';
            elseif ~strcmp(c0, 'affine')
                eqs(k).flag = ['expression_text_unclassified(' c0 ')'];
            end
            continue;
        end
        [eqs(k).cls, eqs(k).coeff, eqs(k).offset, eqs(k).rhs_safe, eqs(k).ws, eqs(k).in_safe] = ...
            mmscore.state.classifyExpression(eqs(k).expr, syms, ctr, inputs, ids, isym);
        if fields
            if strcmp(eqs(k).cls, 'affine')
                cf = zeros(1, numel(inputs)); off = 0;
                for s = sl
                    j = find(inputs == idx(s.source_symbol), 1);
                    cf(j) = cf(j) + double(s.affine_coeff(1));
                    off = off + double(s.affine_offset);
                end
                eqs(k).coeff = cf; eqs(k).offset = off;
            elseif strcmp(eqs(k).cls, 'nonlinear')
                warning('mmscore:state:affineCoeffContradicts', ...
                    'coefficient field on a non-affine expression (operator %s) rejected: %s', sl(1).operator, eqs(k).key);
                eqs(k).cls = 'affine_coeff_contradicts_expression';
            end
        end
    end
end
