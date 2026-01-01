function plan = plan_execution(scenario)
%PLAN_EXECUTION  Dependency-ordered, equation-grouped execution plan.
%
%   plan = PLAN_EXECUTION(scenario)
%
%   Two decisions live here, both of which the per-relation loop used to make
%   implicitly by iterating the JSON array:
%
%   1. ORDER. Relations execute in DEPENDENCY order, not declaration order. An
%      edge s -> t reads s's accumulated state, so every relation writing into s
%      must run first. The relation graph is condensed into strongly connected
%      components (Tarjan), the condensation is topologically sorted, and inside
%      a component the original relative order is kept. Both corpora are acyclic
%      today, so the component path is a documented fallback, not a live one.
%
%   2. GROUPING. Relations are grouped into EQUATIONS. Two relations belong to
%      one equation when they share a target and the same equation identity:
%      `equation_key` when the expression parses, otherwise the canonicalised
%      expression TEXT. Falling back to text rather than letting each relation
%      stand alone is deliberate -- standing alone makes the slots of one
%      equation intersect, which loses contribution, and SEMANTICS.md §3 forbids
%      an under-estimate outright. Distinct texts on one target remain distinct
%      equations and still intersect.
%
%   The order is GROUP-CONTIGUOUS: every slot of an equation runs consecutively.
%   That is what makes a single writeback per equation safe -- nothing else can
%   touch either endpoint model between the first and last slot.
%
%   OUTPUT plan
%     .order        1 x nrel, execution order (relation indices)
%     .group        1 x nrel, equation id per relation
%     .is_last      1 x nrel, true on the last slot of its equation in .order
%     .deferrable   1 x nrel, true when this equation may take ONE writeback
%     .n_groups     number of equations
%     .n_deferred   equations with >1 slot that are deferrable
%     .n_crossmodel equations with >1 slot spanning several source models
%     .why          cellstr, per group, why it is not deferrable ('' when it is)
%
%   DEFERRABLE requires all of: more than one slot is not required (a 1-slot
%   equation is trivially deferrable); every slot shares ONE source model; no
%   slot's argument is the target itself. Cross-model equations are NOT
%   deferrable in this version -- their slots live in different generator column
%   spaces and composing them needs a column mapping (see OPEN_DECISIONS).

    rels = scenario.relations;
    nrel = numel(rels);
    plan = struct('order', 1:nrel, 'group', zeros(1, nrel), ...
                  'is_last', false(1, nrel), 'deferrable', false(1, nrel), ...
                  'n_groups', 0, 'n_deferred', 0, 'n_crossmodel', 0, 'why', {{}});
    if nrel == 0, return; end

    % ---------- equation identity per relation ----------
    key = cell(1, nrel);
    for r = 1:nrel
        ex = '';
        if isfield(rels(r), 'expression') && ~isempty(rels(r).expression)
            ex = rels(r).expression;
        end
        k = ''; ok = false;
        try, [k, ok] = equation_key(ex); catch, ok = false; end
        if ~ok
            % unparsed: group by canonical TEXT, never one-per-relation
            k = ['text:' strjoin(strsplit(strtrim(ex)), ' ')];
        end
        key{r} = sprintf('%s||%s', rels(r).target_symbol, k);
    end
    [ukey, ~, gid] = unique(key, 'stable');
    gid = gid(:)';
    ng = numel(ukey);
    plan.group = gid;
    plan.n_groups = ng;

    members = cell(1, ng);
    for r = 1:nrel, members{gid(r)}(end+1) = r; end

    % ---------- deferrability per group ----------
    why = repmat({''}, 1, ng);
    defer = true(1, ng);
    for g = 1:ng
        m = members{g};
        sm = unique([rels(m).source_model_index]);
        if numel(sm) > 1
            defer(g) = false;
            why{g} = sprintf('cross-model (%d source models)', numel(sm));
            if numel(m) > 1, plan.n_crossmodel = plan.n_crossmodel + 1; end
            continue;
        end
        for r = m
            if strcmp(rels(r).source_symbol, rels(r).target_symbol)
                defer(g) = false;
                why{g} = 'a slot argument is the target itself';
                break;
            end
        end
        if ~defer(g), continue; end
        % SLOT COVERAGE. Composing the declared slots reproduces the equation
        % only if those slots cover every argument the expression names. Where
        % one does not (v1 satellite SOC_post names P_loads but declares no slot
        % for it), the composed image silently omits that argument and
        % UNDER-APPROXIMATES -- it excluded reachable states on the sampled
        % ground truth. v2 has no such equation; this is a guard, not a fix.
        miss = uncovered_arguments(rels, m, scenario.symbols);
        if ~isempty(miss)
            defer(g) = false;
            why{g} = sprintf('expression argument(s) with no declared slot: %s', ...
                             strjoin(miss, ','));
        end
    end
    plan.why = why;
    plan.deferrable = defer(gid);
    plan.n_deferred = sum(arrayfun(@(g) defer(g) && numel(members{g}) > 1, 1:ng));

    % ---------- group-level dependency graph ----------
    writers = containers.Map('KeyType', 'char', 'ValueType', 'any');
    for r = 1:nrel
        t = rels(r).target_symbol;
        if ~isKey(writers, t), writers(t) = []; end
        writers(t) = unique([writers(t), gid(r)]);
    end
    adj = cell(1, ng);
    for r = 1:nrel
        s = rels(r).source_symbol;
        if ~isKey(writers, s), continue; end
        for gsrc = writers(s)
            if gsrc ~= gid(r)
                adj{gsrc}(end+1) = gid(r);
            end
        end
    end
    for g = 1:ng, adj{g} = unique(adj{g}); end

    comp = tarjan_scc(ng, adj);
    ncomp = max(comp);
    cmem = cell(1, ncomp);
    for g = 1:ng, cmem{comp(g)}(end+1) = g; end

    indeg = zeros(1, ncomp);
    cadj = cell(1, ncomp);
    for g = 1:ng
        for h = adj{g}
            if comp(g) ~= comp(h)
                cadj{comp(g)}(end+1) = comp(h);
            end
        end
    end
    for c = 1:ncomp
        cadj{c} = unique(cadj{c});
        for h = cadj{c}, indeg(h) = indeg(h) + 1; end
    end

    firstrel = zeros(1, ncomp);
    for c = 1:ncomp
        firstrel(c) = min(cellfun(@(g) min(members{g}), num2cell(cmem{c})));
    end

    order = [];
    ready = find(indeg == 0);
    while ~isempty(ready)
        [~, pick] = min(firstrel(ready));
        c = ready(pick);
        ready(pick) = [];
        gs = cmem{c};
        [~, gorder] = sort(cellfun(@(g) min(members{g}), num2cell(gs)));
        for g = gs(gorder)
            order = [order, sort(members{g})]; %#ok<AGROW>
        end
        for h = cadj{c}
            indeg(h) = indeg(h) - 1;
            if indeg(h) == 0, ready(end+1) = h; end %#ok<AGROW>
        end
    end
    if numel(order) < nrel
        order = [order, setdiff(1:nrel, order, 'stable')];   % defensive
    end
    plan.order = order;

    seen = false(1, ng);
    for i = numel(order):-1:1
        r = order(i);
        if ~seen(gid(r))
            plan.is_last(r) = true;
            seen(gid(r)) = true;
        end
    end
end

function comp = tarjan_scc(n, adj)
    index = nan(1, n); low = zeros(1, n); onstk = false(1, n);
    comp = zeros(1, n); stk = []; ctr = 0; nc = 0;
    for root = 1:n
        if ~isnan(index(root)), continue; end
        work = [root, 0];
        while ~isempty(work)
            v = work(end, 1); pi = work(end, 2);
            if pi == 0
                ctr = ctr + 1; index(v) = ctr; low(v) = ctr;
                stk(end+1) = v; onstk(v) = true; %#ok<AGROW>
            end
            nbr = adj{v}; rec = false;
            for i = (pi+1):numel(nbr)
                w = nbr(i);
                if isnan(index(w))
                    work(end, 2) = i;
                    work(end+1, :) = [w, 0]; %#ok<AGROW>
                    rec = true; break;
                elseif onstk(w)
                    low(v) = min(low(v), index(w));
                end
            end
            if rec, continue; end
            if low(v) == index(v)
                nc = nc + 1;
                while true
                    w = stk(end); stk(end) = []; onstk(w) = false;
                    comp(w) = nc;
                    if w == v, break; end
                end
            end
            work(end, :) = [];
            if ~isempty(work)
                u = work(end, 1);
                low(u) = min(low(u), low(v));
            end
        end
    end
end

function miss = uncovered_arguments(rels, m, symbols)
%UNCOVERED_ARGUMENTS  Expression arguments with no declared slot in this group.
%   Returns {} when the expression cannot be parsed (nothing to check) or when
%   every named argument is the source of one of the group's relations.
    miss = {};
    ex = '';
    for r = m
        if isfield(rels(r), 'expression') && ~isempty(rels(r).expression)
            ex = rels(r).expression; break;
        end
    end
    if isempty(ex) || ~contains(ex, '='), return; end
    parts = strsplit(ex, '=');
    if numel(parts) ~= 2, return; end
    rhs = parts{2};
    tgt = rels(m(1)).target_symbol;
    toks = regexp(rhs, '[A-Za-z_]\w*', 'match');
    covered = {};
    for r = m, covered{end+1} = rels(r).source_symbol; end %#ok<AGROW>
    seen = {};
    for i = 1:numel(toks)
        t = toks{i};
        if ~any(strcmp(symbols, t)), continue; end   % constant or unknown token
        if strcmp(t, tgt), continue; end
        if any(strcmp(covered, t)), continue; end
        if any(strcmp(seen, t)), continue; end
        seen{end+1} = t; miss{end+1} = t; %#ok<AGROW>
    end
end
