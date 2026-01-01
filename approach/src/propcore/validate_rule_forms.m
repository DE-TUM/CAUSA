function forms = validate_rule_forms(scenario)
%VALIDATE_RULE_FORMS  Every rule edge must be of a form MMSCORE handles.
%
%   forms = validate_rule_forms(scenario)
%
%   A rule edge (operator <= or >=) is propagated as a lookup: the bounded
%   quantity is the edge's SOURCE element and the bound is its TARGET element,
%   with a coefficient-1 pass-through (scope_magnitude, spec_bound_passthrough)
%   and a split at the bound's declared value (build_relation_dispatch). That
%   reading is right only when the rule says exactly `source OP target`. Any
%   other rule would be silently misread, so it is an ERROR here, raised once
%   per run before anything propagates (mmscore:rules:unsupportedForm).
%
%   Accepted forms, per rule edge, in this order:
%     'unit'        the expression is `<source> OP <target>`, OP = rel.operator.
%     'definition'  the left-hand side is not the source symbol, but it IS the
%                   right-hand side of an equation in this scenario that
%                   defines the source (a physical relation targeting it).
%                   Checked by parsing, not by string comparison: the same
%                   scenario symbols, and equal values (relative 1e-12) at the
%                   nominal point and at 100 random points of the input box
%                   c +/- sum|G|. Element ids in the definition are resolved to
%                   symbols first. The rule is then read as `source OP target`.
%     'allow_listed' neither of the above, but the rule is on the reviewed list
%                   below, matched on scenario id, relation id AND the exact
%                   expression text (any edit to the rule voids the entry). Each
%                   entry records why the reading `source OP target` is right.
%
%   OUTPUT: struct array (relation, source, target, operator, form, detail).

    ALLOW = { ...
      % scenario_id, relation id, exact expression, reason
      'robot_mms_01_robotic_welding_cell', 'CR1', 'sqrt(err_x^2+err_y^2) <= tol_r', ...
      ['The left-hand side is r_tcp by the corpus''s own statement: both of ' ...
       'r_tcp''s defining slots (RTCP1, RTCP2) are described "r_tcp = ' ...
       'sqrt(err_x^2+err_y^2) (linearized)". The formal equation in the corpus ' ...
       'is that linearisation, e23 = 0.857727*e1 + 0.514105*e2 + 5.49931e-11, ' ...
       'which is NOT identical to the sqrt at random points, so the ' ...
       '''definition'' check rejects it; the sqrt definition exists in prose ' ...
       'only. Reviewed 2026-09-30 (eval_fix/A1A3_FIX.md): read as ' ...
       'r_tcp <= tol_r on r_tcp''s state.'] };

    forms = struct('relation', {}, 'source', {}, 'target', {}, 'operator', {}, ...
                   'form', {}, 'detail', {});
    syms = scenario.symbols;
    sid = '';
    if isfield(scenario, 'meta') && isfield(scenario.meta, 'scenario_id')
        sid = scenario.meta.scenario_id;
    end

    for r = 1:numel(scenario.relations)
        rel = scenario.relations(r);
        op = ''; if isfield(rel, 'operator'), op = rel.operator; end
        if ~any(strcmp(op, {'<=', '>='})), continue; end

        ex = ''; if isfield(rel, 'expression'), ex = rel.expression; end
        tok = regexp(ex, '^\s*(.+?)\s*(<=|>=)\s*(.+?)\s*$', 'tokens', 'once');
        if isempty(tok) || numel(regexp(ex, '<=|>=|<|>|==')) ~= 1
            unsupported(sid, rel, 'not a single comparison "LHS OP RHS"');
        end
        lhs = tok{1}; eop = tok{2}; rhs = tok{3};
        if ~strcmp(eop, op)
            unsupported(sid, rel, sprintf('expression operator %s differs from the declared operator %s', eop, op));
        end
        if ~strcmp(rhs, rel.target_symbol)
            unsupported(sid, rel, sprintf('right-hand side "%s" is not the bound element %s', rhs, rel.target_symbol));
        end

        if strcmp(lhs, rel.source_symbol)
            form = 'unit'; detail = '';
        else
            [ok, detail] = matches_definition(scenario, rel, lhs);
            if ok
                form = 'definition';
            else
                hit = strcmp(ALLOW(:,1), sid) & strcmp(ALLOW(:,2), rel.id) & strcmp(ALLOW(:,3), ex);
                if any(hit)
                    form = 'allow_listed';
                    detail = sprintf('%s | definition check: %s', ALLOW{find(hit,1), 4}, detail);
                else
                    unsupported(sid, rel, sprintf(['left-hand side "%s" is neither the source ' ...
                        'symbol %s nor its formal definition (%s), and the rule is not on ' ...
                        'the reviewed list'], lhs, rel.source_symbol, detail));
                end
            end
        end
        forms(end+1) = struct('relation', rel.id, 'source', rel.source_symbol, ...
            'target', rel.target_symbol, 'operator', op, 'form', form, 'detail', detail); %#ok<AGROW>
    end
end


function unsupported(sid, rel, why)
    error('mmscore:rules:unsupportedForm', ...
          'rule %s in scenario %s ("%s"): unsupported form: %s', ...
          rel.id, sid, rel.expression, why);
end


function [ok, detail] = matches_definition(scenario, rel, lhs)
%MATCHES_DEFINITION  Is LHS identical to the RHS of an equation defining the
%   rule's source? Same scenario symbols, equal values at the nominal point and
%   at 100 random points of the input box (relative 1e-12).
    ok = false; detail = '';
    syms = scenario.symbols;
    n = numel(syms);
    c = zeros(n, 1); w = zeros(n, 1);
    idmap = containers.Map('KeyType', 'char', 'ValueType', 'char');
    for u = 1:numel(scenario.uncertainties)
        uu = scenario.uncertainties(u);
        c(uu.global_row) = uu.Z.c(uu.global_row);
        w(uu.global_row) = sum(abs(uu.Z.G(uu.global_row, :)));
        if isfield(uu, 'element_id') && ~isempty(uu.element_id)
            idmap(uu.element_id) = syms{uu.global_row};
        end
    end

    defs = {}; ids = {};
    for q = 1:numel(scenario.relations)
        d = scenario.relations(q);
        dop = ''; if isfield(d, 'operator'), dop = d.operator; end
        if any(strcmp(dop, {'<=', '>='})), continue; end
        if ~strcmp(d.target_symbol, rel.source_symbol), continue; end
        if ~isfield(d, 'expression') || isempty(d.expression), continue; end
        k = find(strcmp(defs, d.expression), 1);
        if isempty(k), defs{end+1} = d.expression; ids{end+1} = d.id; %#ok<AGROW>
        else, ids{k} = [ids{k} ',' d.id]; end
    end
    if isempty(defs)
        detail = sprintf('no equation in the scenario defines %s', rel.source_symbol);
        return;
    end

    msgs = {};
    for k = 1:numel(defs)
        drhs = extract_rhs(defs{k});
        % element ids -> symbols (whole tokens only)
        toks = unique(regexp(drhs, '(?<![0-9.\w])([A-Za-z_]\w*)', 'match'));
        for t = 1:numel(toks)
            if isKey(idmap, toks{t}) && ~any(strcmp(syms, toks{t}))
                drhs = regexprep(drhs, ['(?<![\w.])' toks{t} '(?![\w])'], idmap(toks{t}));
            end
        end
        sl = involved(lhs, syms); sd = involved(drhs, syms);
        if ~isequal(sort(sl), sort(sd))
            msgs{end+1} = sprintf('%s: symbols {%s} vs {%s}', ids{k}, strjoin(sl, ','), strjoin(sd, ',')); %#ok<AGROW>
            continue;
        end
        try
            pl = prepare_expr_eval(['x_ = ' lhs], syms, c);
            pd = prepare_expr_eval(['x_ = ' drhs], syms, c);
        catch ME
            msgs{end+1} = sprintf('%s: not parseable (%s)', ids{k}, ME.message); %#ok<AGROW>
            continue;
        end
        idx = find(ismember(syms, sl));
        rs = RandStream('mt19937ar', 'Seed', 20260930);      % local: global rng untouched
        worst = 0;
        for p = 0:100
            x = c;
            if p > 0, x(idx) = c(idx) + w(idx) .* (2 * rand(rs, numel(idx), 1) - 1); end
            wl = pl.ws; wd = pd.ws;
            for j = idx(:)'
                nm = make_safe_name(syms{j}); wl.(nm) = x(j); wd.(nm) = x(j);
            end
            a = eval_expr_in_workspace(pl.rhs_safe, wl);
            b = eval_expr_in_workspace(pd.rhs_safe, wd);
            den = max(abs(a), abs(b));
            if den == 0, rel_d = 0; else, rel_d = abs(a - b) / den; end
            worst = max(worst, rel_d);
        end
        if worst <= 1e-12
            ok = true;
            detail = sprintf('identical to the definition in %s (max relative difference %.3g over nominal + 100 random points)', ids{k}, worst);
            return;
        end
        msgs{end+1} = sprintf('%s: values differ, max relative difference %.3g over nominal + 100 random points', ids{k}, worst); %#ok<AGROW>
    end
    detail = strjoin(msgs, '; ');
end


function s = involved(expr, syms)
    toks = unique(regexp(expr, '(?<![0-9.\w])([A-Za-z_]\w*)', 'match'));
    s = toks(ismember(toks, syms));
end
