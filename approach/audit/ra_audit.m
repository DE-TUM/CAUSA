function R = ra_audit(A)
%RA_AUDIT  Rule-set audit before propagation: contradiction, redundancy, equivalence.
%   R = RA_AUDIT(A), A from RA_LOAD_ARCH. Semantics: audit/fixtures/README.md.
%   Constants: RA_PREREG (audit/PREREGISTRATION.md).
%
%   Each rule is resolved to its effective element(s) by the exact identities
%   only (spec-bound pass-through; single-input affine v = m*u + c scales r, a,
%   a(lambda) by |m|; rho_v stays v's own variable). Rules sharing a base
%   element are decided together, over that group's facts. Rules on different
%   groups share no variables, so the checker is sound per group and
%   INCOMPLETE across elements: any cross-element link other than the two
%   mappings is not modelled.
%
%   Every query is decided exactly in the DNF: each conjunction is one LP,
%   strict rows share a slack t (max t, t <= 1). P-A2: a clause is feasible iff
%   a candidate point satisfies every original row in exact rational arithmetic,
%   infeasible iff a Motzkin/Farkas multiplier vector verifies exactly, and
%   undecided otherwise; TOL_T only sets the near-boundary flag.
%   A DNF above DNF_MAX conjunctions raises; nothing is truncated.
%
%   R.rules : one row per rule (see RA_WRITE_CSV for the columns)
%   R.groups: one entry per group

    P = ra_prereg();
    C.A = A; C.P = P;
    C.orho = containers.Map();           % own retained variable of a mapped v -> bound terms

    nR = numel(A.rules);
    rows = repmat(empty_row(), 1, nR);
    nodes = cell(1, nR);
    anchors = cell(1, nR);

    % ---- 1. resolve every rule ----
    for i = 1:nR
        q = A.rules(i);
        e = A.idx(q.element);
        acc = struct('undef', {{}}, 'nm', {{}}, 'anchors', {{}}, 'uses_ret', false);
        [N, acc] = rphi(C, e, q.phi, acc);
        rows(i).rule_id = q.id; rows(i).element = q.element;
        notes = [{q.note}, A.issues{e}];
        rows(i).note = strjoin(unique(notes(~cellfun(@isempty, notes))), '; ');
        rows(i).corpus_issue = ~isempty(A.issues{e});
        rows(i).uses_ret = acc.uses_ret;
        if ~isempty(acc.undef)
            rows(i).status = 'undefined';
            rows(i).reasons = strjoin(unique(acc.undef), ';');
            rows(i).decision = 'undefined';
        elseif ~isempty(acc.nm)
            rows(i).status = 'not_modelled';
            rows(i).reasons = strjoin(unique(acc.nm), ';');
            rows(i).decision = 'not_modelled';
        else
            rows(i).status = 'defined';
            nodes{i} = N;
            anchors{i} = unique(acc.anchors);
        end
    end

    % ---- 2. group defined rules by shared base elements ----
    def = find(strcmp({rows.status}, 'defined'));
    parent = 1:nR;
    for a = 1:numel(def)
        for b = a+1:numel(def)
            if ~isempty(intersect(anchors{def(a)}, anchors{def(b)}))
                parent = uf_union(parent, def(a), def(b));
            end
        end
    end
    roots = unique(arrayfun(@(i) uf_find(parent, i), def));
    groups = struct('base_elements', {}, 'rules', {}, 'contradiction', {}, 'mus', {}, ...
                    'equivalence_classes', {}, 'dnf_all', {}, 'dnf_max', {}, 'n_lp', {}, ...
                    'runtime_s', {}, 'near', {}, 'undecided_subsets', {});
    for g = roots
        members = def(arrayfun(@(i) uf_find(parent, i), def) == g);
        tg = tic;
        [G, rows] = decide_group(C, members, nodes, anchors, rows);
        G.runtime_s = toc(tg);
        for i = members
            rows(i).runtime_s = G.runtime_s;
        end
        groups(end+1) = G; %#ok<AGROW>
    end

    R.rules  = rows;
    R.groups = groups;
end


% =====================================================================
%  Group decision
% =====================================================================
function [G, rows] = decide_group(C, members, nodes, anchors, rows)
%DECIDE_GROUP  Contradiction (every MUS), redundancy, equivalence for one group.
%   Query results are three-valued (P-A1): 1 sat, 0 unsat (certified), -1 undecided.
    P = C.P;
    n = numel(members);
    Q = nodes(members);
    ids = {rows(members).rule_id};
    base = unique([anchors{members}]);
    uses_ret = [rows(members).uses_ret];

    F = build_facts(C, Q);
    st.dnf_max = 0; st.n_lp = 0;
    near = false(1, n);
    flags = repmat({{}}, 1, n);

    % all rules together
    [s_all, nb, sz, st] = query(C, F, Q, st);
    near = near | nb;
    G.dnf_all = sz;

    G.base_elements = sort(base);
    G.rules = ids;
    G.mus = {};
    G.undecided_subsets = {};
    G.equivalence_classes = {};
    if s_all == -1
        G.contradiction = 'undecided';
        for j = 1:n
            rows(members(j)).redundancy = 'undecided';
            rows(members(j)).decision = 'undecided';
        end
    elseif s_all == 0
        G.contradiction = '1';
        if n > P.MUS_MAX
            error('ruleaudit:mus', 'group {%s} has %d defined rules > MUS_MAX=%d', ...
                  strjoin(G.base_elements, ','), n, P.MUS_MAX);
        end
        found = zeros(0, 1, 'uint32');
        masks = uint32(1:(2^n - 1));
        pc = arrayfun(@(m) sum(bitget(m, 1:n)), masks);
        [~, ord] = sort(pc);            % MATLAB's sort is stable
        for m = masks(ord)
            if any(bitand(found, m) == found), continue; end   % superset of a certified MUS
            sel = logical(bitget(m, 1:n));
            [s, nb, ~, st] = query(C, F, Q(sel), st);
            near(sel) = near(sel) | nb;
            if s == 0
                found(end+1, 1) = m; %#ok<AGROW>
                G.mus{end+1} = sort(ids(sel));
            elseif s == -1
                G.undecided_subsets{end+1} = sort(ids(sel));
            end
        end
        in_mus = false(1, n);
        for k = 1:numel(found), in_mus = in_mus | logical(bitget(found(k), 1:n)); end
        for j = 1:n
            i = members(j);
            rows(i).redundancy = 'not_assessed';
            if in_mus(j), rows(i).decision = 'contradiction';
            else, rows(i).decision = 'in_contradictory_group_not_in_mus';
            end
        end
    else
        G.contradiction = '0';
        for j = 1:n
            others = Q([1:j-1, j+1:n]);
            [s, nb, ~, st] = query(C, F, [others, {neg(Q{j})}], st);
            near(j) = near(j) | nb;
            if s == 1
                red = 'irredundant';
            elseif s == -1
                red = 'undecided';
            else
                [s0, nb0, ~, st] = query(C, F, {neg(Q{j})}, st);
                near(j) = near(j) | nb0;
                if s0 == 1, red = 'redundant';
                elseif s0 == 0, red = 'vacuous';
                else, red = 'redundant'; flags{j}{end+1} = 'vacuity_undecided';
                end
            end
            rows(members(j)).redundancy = red;
            rows(members(j)).decision = red;
        end
        % equivalence: mutual implication under the facts, certified only
        imp = false(n);
        for a = 1:n
            for b = 1:n
                if a == b, continue; end
                [s, nb, ~, st] = query(C, F, {Q{a}, neg(Q{b})}, st);
                imp(a, b) = (s == 0);
                if s == -1
                    flags{a}{end+1} = ['implication_undecided:' ids{a} '->' ids{b}];
                end
                if nb, near([a b]) = true; end
            end
        end
        eqv = imp & imp';
        par = 1:n;
        for a = 1:n
            for b = a+1:n
                if eqv(a, b), par = uf_union(par, a, b); end
            end
        end
        cls = arrayfun(@(i) uf_find(par, i), 1:n);
        for c = unique(cls)
            if nnz(cls == c) >= 2
                G.equivalence_classes{end+1} = sort(ids(cls == c));
            end
        end
    end

    % P-A1 item 1: redundancy conditional on definedness
    cond = uses_ret & ismember({rows(members).decision}, {'redundant', 'vacuous'});
    for c = 1:numel(G.equivalence_classes)
        inc = ismember(ids, G.equivalence_classes{c});
        if any(uses_ret(inc)), cond(inc) = true; end
    end

    G.dnf_max = st.dnf_max;
    G.n_lp = st.n_lp;
    G.near = any(near);
    G.runtime_s = 0;
    key = strjoin(G.base_elements, ',');
    mus_txt = sets_txt(G.mus);
    und_txt = sets_txt(G.undecided_subsets);
    for j = 1:n
        i = members(j);
        rows(i).group = key;
        rows(i).group_contradiction = G.contradiction;
        rows(i).mus = mus_txt;
        rows(i).undecided_subsets = und_txt;
        rows(i).near_boundary = near(j);
        rows(i).conditional = cond(j);
        rows(i).flags = strjoin(flags{j}, ';');
        rows(i).dnf_all = G.dnf_all;
        rows(i).dnf_max = G.dnf_max;
        rows(i).n_lp = G.n_lp;
        for c = 1:numel(G.equivalence_classes)
            if any(strcmp(G.equivalence_classes{c}, ids{j}))
                rows(i).equivalence_class = ['{' strjoin(G.equivalence_classes{c}, ' ') '}'];
            end
        end
    end
end

function t = sets_txt(S)
    t = strjoin(cellfun(@(m) ['{' strjoin(m, ' ') '}'], S, 'UniformOutput', false), ';');
end


% =====================================================================
%  Queries: facts AND nodes, decided over the DNF, three-valued (P-A1)
% =====================================================================
function [s, near, sz, st] = query(C, F, nodes, st)
%QUERY  1 sat (some clause feasible), 0 unsat (every clause certified
%   infeasible), -1 undecided (otherwise).
    P = C.P;
    N = mk_node('and'); N.kids = nodes;
    sz = dnf_size(N);
    if sz > P.DNF_MAX
        error('ruleaudit:dnf', 'query DNF has %g conjunctions > DNF_MAX=%d', sz, P.DNF_MAX);
    end
    st.dnf_max = max(st.dnf_max, sz);
    clauses = dnf(N);
    near = false; any_undecided = false; near_feasible = false;
    for k = 1:numel(clauses)
        [c, nb] = clause_lp(C, F, clauses{k});
        st.n_lp = st.n_lp + 1;
        if c == 1 && ~nb
            s = 1; near = false; return;
        end
        if c == 1, near_feasible = true; end
        if c == -1, any_undecided = true; end
        near = near || nb;
    end
    if near_feasible
        s = 1; near = true;
    elseif any_undecided
        s = -1;
    else
        s = 0;
    end
end

function [c, near] = clause_lp(C, F, lits)
%CLAUSE_LP  One DNF clause under P-A2: 1 feasible (a candidate point verifies
%   every original row exactly), 0 infeasible (a multiplier vector verifies
%   exactly), -1 undecided (neither). No tolerance decides; TOL_T only flags.
    P = C.P;
    nv = numel(F.vars);
    Ale = zeros(0, nv); ble = zeros(0, 1);
    Alt = zeros(0, nv); blt = zeros(0, 1);
    for k = 1:numel(lits)
        L = lits(k);
        row = zeros(1, nv);
        for j = 1:numel(L.vars)
            cc = F.vidx(L.vars{j});
            row(cc) = row(cc) + L.coef(j);
        end
        if strcmp(L.type, 'le'), Ale(end+1, :) = row; ble(end+1, 1) = L.rhs; %#ok<AGROW>
        else,                    Alt(end+1, :) = row; blt(end+1, 1) = L.rhs; %#ok<AGROW>
        end
    end
    S.Ans = [F.Aineq; Ale];  S.bns = [F.bineq; ble];
    S.Alt = Alt; S.blt = blt; S.Aeq = F.Aeq; S.beq = F.beq;
    near = false;
    if nv == 0                          % constant group: an empty clause over no variables holds
        c = 1; return;
    end
    ns = size(Alt, 1);
    lb = zeros(nv, 1); ub = inf(nv, 1);

    near_if_feasible = false;
    % --- decision LP (C1) ---
    if ns == 0
        [x1, ~, flag] = linprog(zeros(nv, 1), S.Ans, S.bns, S.Aeq, S.beq, lb, ub, P.LP);
        check_flag(flag);
        if flag == 1 && sat_point(S, x1), c = 1; return; end
        lam = [];
    else
        f   = [zeros(nv, 1); -1];
        Ain = [S.Ans, zeros(size(S.Ans, 1), 1); Alt, ones(ns, 1)];
        Aeq = [S.Aeq, zeros(size(S.Aeq, 1), 1)];
        [x1, ~, flag, ~, lam] = linprog(f, Ain, [S.bns; blt], Aeq, S.beq, [lb; -inf], [ub; 1], P.LP);
        check_flag(flag);
        if flag == 1
            % P-A2 near-boundary flag: only for a clause certified FEASIBLE (set at each
            % 'c = 1' return below), from the decision LP's float slack t* <= 10*TOL_T
            near_if_feasible = (x1(end) <= P.NEAR_HI);
            if sat_point(S, x1(1:nv)), c = 1; near = near_if_feasible; both_check(S, lam); return; end
        end
    end
    nonstrict_ok = (flag == 1);
    cand = {};                                    % float candidates that failed the exact check (P-A3 step 2)
    if flag == 1, cand{end+1} = x1(1:nv); end

    % --- search candidates C2 (strict rows normalised) and C3 (all inequality rows normalised) ---
    if nonstrict_ok
        if ns > 0
            x2 = search_lp(C, S, false);
            if ~isempty(x2) && sat_point(S, x2), c = 1; near = near_if_feasible; both_check(S, lam); return; end
            if ~isempty(x2), cand{end+1} = x2; end
        end
        % P-A3 step 1 (2026-10-21): implicit equalities, certified exactly, then C1-C3 on the reduced set
        [eqrow, fixv] = implicit_equalities(C, S);
        if any(eqrow) || any(fixv)
            R2 = reduce_system(S, eqrow, fixv);
            for xr = reduced_candidates(C, R2)
                x = zeros(nv, 1); x(~fixv) = xr{1};
                if sat_point(S, x), c = 1; near = near_if_feasible; both_check(S, lam); return; end
                cand{end+1} = x; %#ok<AGROW>
            end
        end
        x3 = search_lp(C, S, true);
        if ~isempty(x3) && sat_point(S, x3), c = 1; near = near_if_feasible; both_check(S, lam); return; end
        if ~isempty(x3), cand{end+1} = x3; end
        % P-A3 step 2: rationalise each candidate and project it exactly onto its tight rows
        for k = 1:numel(cand)
            if project_check(S, cand{k}, eqrow, fixv)
                c = 1; near = near_if_feasible; both_check(S, lam); return;
            end
        end
    end

    % --- infeasibility certificates ---
    if nonstrict_ok
        if ns > 0 && ~isempty(lam)
            mi = size(S.Ans, 1);
            y_ns = col(lam.ineqlin, 1, mi);  y_s = col(lam.ineqlin, mi+1, mi+ns);
            z = col(lam.eqlin, 1, size(S.Aeq, 1));
            if cert_strict(S, y_ns, y_s, z), c = 0; return; end
        end
        c = -1; return;
    end
    [c, near] = nonstrict_infeasible(C, S);
end

% =====================================================================
%  P-A3 (2026-10-21): implicit equalities and exact projection
%  Float thresholds below only SELECT candidates; every decision rests on an
%  exact certificate or an exact check in rational arithmetic.
% =====================================================================
function [eqrow, fixv] = implicit_equalities(C, S)
%IMPLICIT_EQUALITIES  Rows of S.Ans and bounds x >= 0 that hold with equality on the whole non-strict set, each
%   certified exactly: y >= 0, z with A'y + E'z >= 0 and b'y + e'z <= 0 makes every row with y > 0 tight and every
%   variable with (A'y + E'z) > 0 zero, for every feasible x >= 0.
    m = size(S.Ans, 1); nv = size(S.Ans, 2); me = size(S.Aeq, 1);
    eqrow = false(m, 1); fixv = false(nv, 1);
    lb = zeros(nv, 1); ub = inf(nv, 1);
    sel = @(v, ref) v <= C.P.TOL_T * max(1, abs(ref));          % candidate selection only
    for i = 1:m                                               % max slack of row i = b_i - min A_i x
        if eqrow(i), continue; end
        [~, fv, flag, ~, lam] = linprog(S.Ans(i, :)', S.Ans, S.bns, S.Aeq, S.beq, lb, ub, C.P.LP);
        if flag ~= 1 || ~sel(S.bns(i) - fv, S.bns(i)), continue; end
        y = col(lam.ineqlin, 1, m); y(i) = y(i) + 1; z = col(lam.eqlin, 1, me);
        [ok, yr, mu] = eq_cert(S, y, z, i, 0);
        if ok, eqrow = eqrow | yr; fixv = fixv | mu; end
    end
    for j = 1:nv                                              % max x_j over the set
        if fixv(j), continue; end
        cj = zeros(nv, 1); cj(j) = -1;
        [~, fv, flag, ~, lam] = linprog(cj, S.Ans, S.bns, S.Aeq, S.beq, lb, ub, C.P.LP);
        if flag ~= 1 || ~sel(-fv, 1), continue; end
        [ok, yr, mu] = eq_cert(S, col(lam.ineqlin, 1, m), col(lam.eqlin, 1, me), 0, j);
        if ok, eqrow = eqrow | yr; fixv = fixv | mu; end
    end
end

function [ok, yrow, muv] = eq_cert(S, y, z, irow, jvar)
%EQ_CERT  Exact check of an implicit-equality certificate, first with the multipliers as exact floats, then as
%   rational approximations. IROW > 0: row irow must carry y > 0; JVAR > 0: variable jvar must get mu > 0.
    ok = false; yrow = false(size(S.Ans, 1), 1); muv = false(size(S.Ans, 2), 1);
    y = max(y(:), 0);
    for mode = {'f', 'r'}
        Y = sym(y, mode{1}); Z = sym(z(:), mode{1});
        if irow > 0 && ~isAlways(Y(irow) > 0), continue; end
        mu = sym(S.Ans, 'f').' * Y;
        if ~isempty(Z), mu = mu + sym(S.Aeq, 'f').' * Z; end
        if ~all(isAlways(mu >= 0)), continue; end
        by = sym(S.bns, 'f').' * Y;
        if ~isempty(Z), by = by + sym(S.beq, 'f').' * Z; end
        if ~isAlways(by <= 0), continue; end
        if jvar > 0 && ~isAlways(mu(jvar) > 0), continue; end
        ok = true; yrow = logical(isAlways(Y > 0)); muv = logical(isAlways(mu > 0));
        return;
    end
end

function R2 = reduce_system(S, eqrow, fixv)
%REDUCE_SYSTEM  Certified equality rows move to the equalities; fixed variables (= 0) are removed.
    keep = ~fixv;
    R2.Ans = S.Ans(~eqrow, keep); R2.bns = S.bns(~eqrow);
    R2.Alt = S.Alt(:, keep);      R2.blt = S.blt;
    R2.Aeq = [S.Aeq(:, keep); S.Ans(eqrow, keep)]; R2.beq = [S.beq; S.bns(eqrow)];
    nz = any(R2.Aeq ~= 0, 2) | R2.beq ~= 0;          % drop rows that became 0 = 0
    R2.Aeq = R2.Aeq(nz, :); R2.beq = R2.beq(nz);
end

function X = reduced_candidates(C, R2)
%REDUCED_CANDIDATES  C1 (decision LP with the strict slack), C2 (strict rows normalised) and C3 (all inequality rows
%   normalised) on the reduced system; float points in the reduced variables (candidates only).
    X = {};
    nv = size(R2.Ans, 2); ns = size(R2.Alt, 1);
    if nv == 0, X = {zeros(0, 1)}; return; end
    lb = zeros(nv, 1); ub = inf(nv, 1);
    if ns == 0
        [x, ~, flag] = linprog(zeros(nv, 1), R2.Ans, R2.bns, R2.Aeq, R2.beq, lb, ub, C.P.LP);
        if flag == 1, X{end+1} = x; end
    else
        Ain = [R2.Ans, zeros(size(R2.Ans, 1), 1); R2.Alt, ones(ns, 1)];
        [x, ~, flag] = linprog([zeros(nv, 1); -1], Ain, [R2.bns; R2.blt], [R2.Aeq, zeros(size(R2.Aeq, 1), 1)], R2.beq, ...
                               [lb; -inf], [ub; 1], C.P.LP);
        if flag == 1, X{end+1} = x(1:nv); end
        x2 = search_lp(C, R2, false);
        if ~isempty(x2), X{end+1} = x2; end
    end
    x3 = search_lp(C, R2, true);
    if ~isempty(x3), X{end+1} = x3; end
end

function ok = project_check(S, x, eqrow, fixv)
%PROJECT_CHECK  Rationalise x, fix variables certified 0 or at 0 in floating point, project exactly onto the tight
%   rows (equalities, certified equalities, rows the float point meets with a tiny slack), and check every original
%   row exactly.
    ok = false;
    nv = numel(x); x = max(x(:), 0);
    zr = fixv(:) | (x <= 1e-12 * max(1, max(abs(x))));      % selection only
    X = sym(x, 'f'); X(zr) = 0;
    free = find(~zr);
    sl = S.bns - S.Ans * x;
    tight = eqrow(:) | (abs(sl) <= 1e-9 * max(1, abs(S.bns)));   % selection only
    AT = [S.Aeq; S.Ans(tight, :)]; bT = [S.beq; S.bns(tight)];
    if ~isempty(AT) && ~isempty(free)
        A = sym(AT(:, free), 'f');
        r = sym(bT, 'f') - sym(AT, 'f') * X;
        Rr = rref(A.');                                        % pivot columns of A' = independent rows of A
        piv = [];
        for i = 1:size(Rr, 1)
            j = find(isAlways(Rr(i, :) ~= 0), 1);
            if ~isempty(j), piv(end+1) = j; end %#ok<AGROW>
        end
        if ~isempty(piv)
            A1 = A(piv, :); r1 = r(piv);
            X(free) = X(free) + A1.' * ((A1 * A1.') \ r1);
        end
    end
    if any(~isAlways(X >= 0)), return; end
    if ~isempty(S.Ans) && any(~isAlways(sym(S.Ans, 'f') * X <= sym(S.bns, 'f'))), return; end
    if ~isempty(S.Alt) && any(~isAlways(sym(S.Alt, 'f') * X < sym(S.blt, 'f'))), return; end
    if ~isempty(S.Aeq) && any(~isAlways(sym(S.Aeq, 'f') * X == sym(S.beq, 'f'))), return; end
    ok = true;
    if nv == 0, ok = true; end
end

function both_check(S, lam)
%BOTH_CHECK  P-A2: a clause certified feasible must not also carry a verified
%   infeasibility certificate; that is impossible in exact arithmetic.
    if isempty(lam) || isempty(S.Alt), return; end
    mi = size(S.Ans, 1); ns = size(S.Alt, 1);
    if cert_strict(S, col(lam.ineqlin, 1, mi), col(lam.ineqlin, mi+1, mi+ns), ...
                   col(lam.eqlin, 1, size(S.Aeq, 1)))
        error('ruleaudit:certificate', 'both a satisfying point and an infeasibility certificate verify exactly');
    end
end

function x = search_lp(C, S, all_rows)
%SEARCH_LP  Candidate generation only (P-A2 C2/C3); the point is verified on the original rows.
    nv = size(S.Ans, 2);
    nrm = @(A) max(abs(A), [], 2);
    As = S.Alt; bs = S.blt;
    ds = nrm(As); ds(ds == 0) = 1;
    As = As ./ ds; bs = bs ./ ds;
    if all_rows
        An = S.Ans; bn = S.bns; dn = nrm(An); dn(dn == 0) = 1;
        An = An ./ dn; bn = bn ./ dn;
        Ain = [An, ones(size(An, 1), 1); As, ones(size(As, 1), 1)];
        bin = [bn; bs];
    else
        Ain = [S.Ans, zeros(size(S.Ans, 1), 1); As, ones(size(As, 1), 1)];
        bin = [S.bns; bs];
    end
    Aeq = [S.Aeq, zeros(size(S.Aeq, 1), 1)];
    [xx, ~, flag] = linprog([zeros(nv, 1); -1], Ain, bin, Aeq, S.beq, ...
                            [zeros(nv, 1); -inf], [inf(nv, 1); 1], C.P.LP);
    check_flag(flag);
    if flag == 1, x = xx(1:nv); else, x = []; end
end

function [c, near] = nonstrict_infeasible(C, S)
%NONSTRICT_INFEASIBLE  Non-strict part infeasible per linprog: Farkas certificate
%   from the v* LP, verified exactly (P-A2); otherwise undecided.
    P = C.P;
    nv = size(S.Ans, 2);
    me = size(S.Aeq, 1); mi = size(S.Ans, 1);
    A = [S.Ans, -ones(mi, 1); S.Aeq, -ones(me, 1); -S.Aeq, -ones(me, 1)];
    b = [S.bns; S.beq; -S.beq];
    [x, ~, flag, ~, lam] = linprog([zeros(nv, 1); 1], A, b, [], [], [zeros(nv, 1); 0], [], P.LP);
    check_flag(flag);
    near = false;
    if flag ~= 1, c = -1; return; end
    y = col(lam.ineqlin, 1, mi + 2*me);
    y_ns = y(1:mi); z = y(mi+1:mi+me) - y(mi+me+1:end);
    if cert_nonstrict(S, y_ns, z)
        c = 0;              % infeasible clauses are never flagged (P-A2: flag is for feasible clauses)
    else
        c = -1;
    end
end

function v = col(x, i0, i1)
%COL  Entries i0..i1 of a multiplier vector; absent multipliers are zeros (fixes the
%   91ceb56 crash where lambda.eqlin = [] made an && operand empty).
    n = max(i1 - i0 + 1, 0);
    v = zeros(n, 1);
    if isempty(x) || n == 0, return; end
    x = x(:);
    take = i0:min(i1, numel(x));
    v(1:numel(take)) = x(take);
end

% =====================================================================
%  Exact verification (P-A2): doubles converted exactly to rationals
% =====================================================================
function ok = sat_point(S, x)
%SAT_POINT  Some transformation of x (clip at 0; zero tiny entries) satisfies
%   every original row exactly.
    x = max(x(:), 0);
    cands = {x};
    small = abs(x) < 1e-12 * max(1, max(abs(x)));
    if any(small & x ~= 0)
        x2 = x; x2(small) = 0; cands{end+1} = x2;
    end
    ok = false;
    for k = 1:numel(cands)
        if exact_rows(S, cands{k}), ok = true; return; end
    end
end

function ok = exact_rows(S, x)
    ok = false;
    for i = 1:size(S.Ans, 1)
        if exact_cmp(S.Ans(i, :), x, S.bns(i)) > 0, return; end
    end
    for i = 1:size(S.Alt, 1)
        if exact_cmp(S.Alt(i, :), x, S.blt(i)) >= 0, return; end
    end
    for i = 1:size(S.Aeq, 1)
        if exact_cmp(S.Aeq(i, :), x, S.beq(i)) ~= 0, return; end
    end
    ok = true;
end

function s = exact_cmp(a, x, b)
%EXACT_CMP  sign(a*x - b), computed exactly.
    acc = java.math.BigDecimal(0);
    for j = find(a ~= 0 & x(:)' ~= 0)
        acc = acc.add(java.math.BigDecimal(a(j)).multiply(java.math.BigDecimal(x(j))));
    end
    s = acc.compareTo(java.math.BigDecimal(b));
end

function ok = cert_strict(S, y_ns, y_s, z)
%CERT_STRICT  Motzkin with x >= 0: mu = A_ns'y_ns + A_s'y_s + A_eq'z >= 0
%   componentwise, and b'y < 0, or b'y <= 0 with sum(y_s) > 0. Exact.
    y_ns = max(y_ns, 0); y_s = max(y_s, 0);
    ok = false;
    if ~mu_nonneg(S, y_ns, y_s, z), return; end
    by = exact_dot([S.bns; S.blt; S.beq], [y_ns; y_s; z]);
    zero = java.math.BigDecimal(0);
    if by.compareTo(zero) < 0, ok = true; return; end
    ok = by.compareTo(zero) == 0 && any(y_s > 0);
end

function ok = cert_nonstrict(S, y_ns, z)
%CERT_NONSTRICT  Farkas with x >= 0: mu >= 0 and b'y < 0. Exact.
    y_ns = max(y_ns, 0);
    ok = false;
    if ~mu_nonneg(S, y_ns, zeros(size(S.Alt, 1), 1), z), return; end
    by = exact_dot([S.bns; S.beq], [y_ns; z]);
    ok = by.compareTo(java.math.BigDecimal(0)) < 0;
end

function ok = mu_nonneg(S, y_ns, y_s, z)
    M = [S.Ans; S.Alt; S.Aeq];  w = [y_ns; y_s; z];
    ok = false;
    for j = 1:size(M, 2)
        if exact_dot(M(:, j), w).compareTo(java.math.BigDecimal(0)) < 0, return; end
    end
    ok = true;
end

function acc = exact_dot(a, w)
    acc = java.math.BigDecimal(0);
    for i = find(a(:)' ~= 0 & w(:)' ~= 0)
        acc = acc.add(java.math.BigDecimal(a(i)).multiply(java.math.BigDecimal(w(i))));
    end
end

function check_flag(flag)
    if ~any(flag == [1, -2])
        error('ruleaudit:lp', 'linprog exitflag %d: no decision is made on it', flag);
    end
end


% =====================================================================
%  Facts of a group
% =====================================================================
function F = build_facts(C, Q)
    A = C.A;
    vars = {};
    for i = 1:numel(Q), vars = [vars, node_vars(Q{i})]; end %#ok<AGROW>
    % own retained variables pull in their bound's variables
    ov = vars(startsWith(vars, 'orho@'));
    for k = 1:numel(ov)
        T = C.orho(ov{k});
        vars = [vars, {T.terms.var}]; %#ok<AGROW>
    end
    bases = {};
    for k = 1:numel(vars)
        p = strsplit(vars{k}, '@');
        if ~strcmp(p{1}, 'orho'), bases{end+1} = p{2}; end %#ok<AGROW>
    end
    bases = unique(bases);

    rowsI = {}; rowsE = {};                      % {vars, coef, rhs}
    for k = 1:numel(bases)
        b = bases{k}; e = A.idx(b);
        lam = ['lam@' b];
        vars{end+1} = lam; %#ok<AGROW>
        if A.lam_zero(e), rowsE{end+1} = {{lam}, 1, 0}; end %#ok<AGROW>
        reach = {};
        for s = find(A.is_source)
            if s == e || A.anc{e}(s)
                reach{end+1} = ['a@' b '@' A.names{s}]; %#ok<AGROW>
            end
        end
        vars = [vars, reach]; %#ok<AGROW>
        % referenced contributions of sources that do not reach b are 0
        pre = ['a@' b '@'];
        av = vars(startsWith(vars, pre));
        for j = 1:numel(av)
            if ~any(strcmp(reach, av{j})), rowsE{end+1} = {av(j), 1, 0}; end %#ok<AGROW>
        end
        r_def = A.is_source(e) || ~isempty(A.phys_in{e}) || ~isnan(A.value(e));
        if r_def
            r = ['r@' b];
            vars{end+1} = r; %#ok<AGROW>
            rowsI{end+1} = {[{r}, reach, {lam}], [1, -ones(1, numel(reach)), -1], 0}; %#ok<AGROW>
            rho = ['rho@' b];
            if any(strcmp(vars, rho))
                rowsI{end+1} = {{rho, r}, [1, -1], 0}; %#ok<AGROW>
            end
        end
    end
    for k = 1:numel(ov)
        T = C.orho(ov{k});
        if numel(T.terms) == 1      % rho_v <= |m| r_u ; a max of several terms is left out (sound)
            rowsI{end+1} = {{ov{k}, T.terms.var}, [1, -T.terms.coef], 0}; %#ok<AGROW>
        end
    end

    F.vars = unique(vars, 'stable');
    F.vidx = containers.Map('KeyType', 'char', 'ValueType', 'double');
    for k = 1:numel(F.vars), F.vidx(F.vars{k}) = k; end
    nv = numel(F.vars);
    [F.Aineq, F.bineq] = to_mat(F, rowsI, nv);
    [F.Aeq,   F.beq]   = to_mat(F, rowsE, nv);
end

function [M, b] = to_mat(F, rows, nv)
    M = zeros(numel(rows), nv); b = zeros(numel(rows), 1);
    for k = 1:numel(rows)
        vs = rows{k}{1}; cf = rows{k}{2};
        if isscalar(cf), cf = repmat(cf, 1, numel(vs)); end
        for j = 1:numel(vs)
            c = F.vidx(vs{j});
            M(k, c) = M(k, c) + cf(j);
        end
        b(k) = rows{k}{3};
    end
end


% =====================================================================
%  Rule resolution: formula -> node tree over base variables
% =====================================================================
function [N, acc] = rphi(C, e, phi, acc)
    A = C.A;
    switch phi.op
        case 'mag'
            eps = check_eps(phi.eps);
            [Rd, acc] = use_reading(C, e, phi.k, acc);
            N = mk_node('and');
            if isempty(Rd), return; end
            for t = Rd.terms(:)'
                N.kids{end+1} = mk_lit('le', {t.var}, t.coef, eps);
            end
            if isempty(N.kids), N = mk_node('true'); end
        case 'nondeg'
            [Rd, acc] = use_reading(C, e, phi.k, acc);
            N = mk_node('or');
            if isempty(Rd), return; end
            for t = Rd.terms(:)'
                N.kids{end+1} = mk_lit('lt', {t.var}, -t.coef, 0);
            end
            if isempty(N.kids), N = mk_node('false'); end
        case 'src'
            [names, epss] = src_pairs(phi.eps);
            N = mk_node('and');
            for k = 1:numel(names)
                eps = check_eps(epss(k));
                s = names{k};
                if ~isKey(A.idx, s) || ~A.is_source(A.idx(s))
                    acc.undef{end+1} = 'malformed_src';
                    continue;
                end
                Rd = rd(C, e, 'a', s, 0);
                acc = merge(acc, Rd);
                if ~strcmp(Rd.st, 'ok'), continue; end
                for t = Rd.terms(:)'
                    N.kids{end+1} = mk_lit('le', {t.var}, t.coef, eps);
                end
            end
            if isempty(N.kids), N = mk_node('true'); end
        case {'and', 'or'}
            N = mk_node(phi.op);
            args = phi.args;
            if isstruct(args), args = num2cell(args(:)'); end
            if isempty(args), error('ruleaudit:input', '%s without arguments', phi.op); end
            for k = 1:numel(args)
                [Nk, acc] = rphi(C, e, args{k}, acc);
                N.kids{end+1} = Nk;
            end
        otherwise
            error('ruleaudit:language', 'operator "%s" is outside the rule language', phi.op);
    end
end

function [Rd, acc] = use_reading(C, e, k, acc)
    switch k
        case 'arr', qty = 'r';
        case 'ret', qty = 'rho'; acc.uses_ret = true;
        otherwise, error('ruleaudit:language', 'reading "%s" is not arr or ret', k);
    end
    Rd = rd(C, e, qty, '', 0);
    acc = merge(acc, Rd);
    if ~strcmp(Rd.st, 'ok'), Rd = []; end
end

function acc = merge(acc, Rd)
    switch Rd.st
        case 'undef', acc.undef = [acc.undef, Rd.reasons];
        case 'nm',    acc.nm    = [acc.nm,    Rd.reasons];
        otherwise,    acc.anchors = [acc.anchors, Rd.anchors];
    end
end

function eps = check_eps(eps)
    if ~isnumeric(eps) || ~isscalar(eps) || ~isfinite(eps) || eps < 0
        error('ruleaudit:language', 'eps must be a finite number >= 0');
    end
end

function [names, epss] = src_pairs(E)
    if isstruct(E) && all(isfield(E, {'source', 'eps'}))
        names = arrayfun(@(x) char(x.source), E(:)', 'UniformOutput', false);
        epss  = arrayfun(@(x) x.eps, E(:)');
    elseif isstruct(E) && isscalar(E)
        names = fieldnames(E)';
        epss  = cellfun(@(f) E.(f), names);
    else
        error('ruleaudit:input', 'src eps must map source names to eps');
    end
end


% =====================================================================
%  Readings and the effective-element mapping
% =====================================================================
function R = rd(C, e, qty, s, depth)
%RD  Reading qty in {r, rho, a, lam} of element e (source s for 'a'),
%    as max over terms coef*var (no terms = constant 0).
    A = C.A; n = A.names{e};
    if depth > 200
        error('ruleaudit:cycle', 'mapping recursion too deep at %s', n);
    end
    % (1) specification bound: pass-through (r, rho, a, lambda)
    if ~isempty(A.rule_in{e})
        if ~isempty(A.phys_in{e}), R = mk_nm('bound_with_physical_relation'); return; end
        ri = A.rule_in{e};
        if isscalar(ri)
            R = rd(C, A.redges(ri).bounded, qty, s, depth + 1); return;
        end
        if ~strcmp(qty, 'r'), R = mk_nm('multi_edge_bound'); return; end   % [C3]
        R = mk_ok(empty_terms(), {});
        for k = ri
            R = combine_max(R, rd(C, A.redges(k).bounded, 'r', s, depth + 1));
        end
        return;
    end
    % (2) single-input affine relation, v's only equation
    [isaff, u, m] = single_affine(A, e);
    if isaff
        Ru = rd(C, u, 'r', s, depth + 1);
        if strcmp(Ru.st, 'ok')          % u's arrival undefined: v stays a base (not mapped)
            m = abs(m);
            if strcmp(qty, 'rho')
                why = ret_why(A, e);
                if ~isempty(why), R = mk_undef(why); return; end
            end
            if m == 0
                R = mk_ok(empty_terms(), {n}); return;      % constant 0, anchors itself
            end
            if strcmp(qty, 'rho')
                v = ['orho@' n];
                C.orho(v) = scale(Ru, m);
                R = mk_ok(struct('coef', 1, 'var', v), Ru.anchors); return;
            end
            R = scale(rd(C, u, qty, s, depth + 1), m); return;
        end
    end
    % (3) base element
    switch qty
        case 'r'
            if A.is_source(e) || ~isempty(A.phys_in{e}) || ~isnan(A.value(e))
                R = mk_ok(struct('coef', 1, 'var', ['r@' n]), {n});
            else
                R = mk_undef({'arr_undefined_no_value'});
            end
        case 'rho'
            why = ret_why(A, e);
            if isempty(why), R = mk_ok(struct('coef', 1, 'var', ['rho@' n]), {n});
            else, R = mk_undef(why);
            end
        case 'a'
            R = mk_ok(struct('coef', 1, 'var', ['a@' n '@' s]), {n});
        case 'lam'
            R = mk_ok(struct('coef', 1, 'var', ['lam@' n]), {n});
    end
end

function why = ret_why(A, e)
%RET_WHY  Reasons the retained reading of e is undefined (empty: defined).
%   OQ-12: defined iff >= 1 value limit, every limit's bound a fixed value.
%   No defining relation is required (a root with a limit is defined). A
%   declared band never defines it.
    why = {};
    if A.n_limits(e) == 0
        why{end+1} = 'ret_no_specification';
    elseif ~A.limits_fixed(e)
        why{end+1} = 'ret_limit_not_fixed';
    end
end

function [tf, u, m] = single_affine(A, e)
    tf = false; u = 0; m = 0;
    k = A.phys_in{e};
    if isscalar(k) && strcmp(A.phys(k).form, 'affine') && isscalar(A.phys(k).inputs)
        tf = true; u = A.phys(k).inputs; m = A.phys(k).coeffs(1);
    end
end

function R = mk_ok(terms, anchors), R = struct('st', 'ok', 'reasons', {{}}, 'terms', terms, 'anchors', {anchors}); end
function R = mk_undef(why), R = struct('st', 'undef', 'reasons', {why}, 'terms', empty_terms(), 'anchors', {{}}); end
function R = mk_nm(why),    R = struct('st', 'nm', 'reasons', {{why}}, 'terms', empty_terms(), 'anchors', {{}}); end
function T = empty_terms(),  T = struct('coef', {}, 'var', {}); end

function R = scale(R, m)
    for k = 1:numel(R.terms), R.terms(k).coef = R.terms(k).coef * m; end
end

function R = combine_max(R, Q)
    if strcmp(R.st, 'undef') || strcmp(Q.st, 'undef')
        R = mk_undef(unique([R.reasons, Q.reasons]));
    elseif strcmp(R.st, 'nm') || strcmp(Q.st, 'nm')
        R = mk_nm(strjoin(unique([R.reasons, Q.reasons]), ';'));
    else
        R.terms = [R.terms(:); Q.terms(:)]';
        R.anchors = [R.anchors, Q.anchors];
    end
end


% =====================================================================
%  Formula nodes, negation, DNF
% =====================================================================
function N = mk_node(type)
    N = struct('type', type, 'kids', {{}}, 'vars', {{}}, 'coef', [], 'rhs', 0);
end

function N = mk_lit(type, vars, coef, rhs)
    N = mk_node(type); N.vars = vars; N.coef = coef; N.rhs = rhs;
end

function N = neg(N)
%NEG  Used only inside the checker; turns atoms into (strict) inequalities.
    switch N.type
        case 'and',  N.type = 'or';  N.kids = cellfun(@neg, N.kids, 'UniformOutput', false);
        case 'or',   N.type = 'and'; N.kids = cellfun(@neg, N.kids, 'UniformOutput', false);
        case 'le',   N = mk_lit('lt', N.vars, -N.coef, -N.rhs);     % not(ax <= b): -ax < -b
        case 'lt',   N = mk_lit('le', N.vars, -N.coef, -N.rhs);     % not(ax < b):  -ax <= -b
        case 'true', N = mk_node('false');
        case 'false',N = mk_node('true');
    end
end

function s = dnf_size(N)
    switch N.type
        case {'le', 'lt', 'true'}, s = 1;
        case 'false', s = 0;
        case 'and', s = 1; for k = 1:numel(N.kids), s = s * dnf_size(N.kids{k}); end
        case 'or',  s = 0; for k = 1:numel(N.kids), s = s + dnf_size(N.kids{k}); end
    end
end

function D = dnf(N)
%DNF  Cell array of clauses; each clause is a struct array of literals.
    switch N.type
        case {'le', 'lt'}, D = {N};
        case 'true',  D = {mk_empty_clause()};
        case 'false', D = {};
        case 'or'
            D = {};
            for k = 1:numel(N.kids), D = [D, dnf(N.kids{k})]; end %#ok<AGROW>
        case 'and'
            D = {mk_empty_clause()};
            for k = 1:numel(N.kids)
                Dk = dnf(N.kids{k});
                E = cell(1, numel(D) * numel(Dk)); c = 0;
                for a = 1:numel(D)
                    for b = 1:numel(Dk)
                        c = c + 1; E{c} = [D{a}(:); Dk{b}(:)]';
                    end
                end
                D = E;
            end
    end
end

function L = mk_empty_clause()
    L = repmat(mk_node('le'), 1, 0);
end

function v = node_vars(N)
    switch N.type
        case {'le', 'lt'}, v = N.vars;
        case {'and', 'or'}
            v = {};
            for k = 1:numel(N.kids), v = [v, node_vars(N.kids{k})]; end %#ok<AGROW>
        otherwise, v = {};
    end
end


% =====================================================================
%  Misc
% =====================================================================
function r = empty_row()
    r = struct('rule_id', '', 'element', '', 'status', '', 'reasons', '', ...
               'group', '', 'group_contradiction', '', 'decision', '', ...
               'redundancy', '', 'mus', '', 'equivalence_class', '', ...
               'near_boundary', false, 'dnf_all', NaN, 'dnf_max', NaN, 'n_lp', 0, ...
               'runtime_s', NaN, 'uses_ret', false, 'note', '', 'corpus_issue', false, ...
               'conditional', false, 'undecided_subsets', '', 'flags', '');
end

function p = uf_find(p, i)
    while p(i) ~= i, i = p(i); end
    p = i;
end

function par = uf_union(par, a, b)
    ra = uf_find(par, a); rb = uf_find(par, b);
    if ra ~= rb, par(max(ra, rb)) = min(ra, rb); end
end
