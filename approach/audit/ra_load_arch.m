function A = ra_load_arch(src)
%RA_LOAD_ARCH  Load a rule-audit architecture (fixture schema, audit/fixtures/README.md).
%   A = RA_LOAD_ARCH(jsonPath) or RA_LOAD_ARCH(decodedStruct).
%   Returns elements, physical relations, rule edges, rules, and the derived
%   structure the audit needs: roots, sources, ancestors in the physical
%   relation graph (rule edges excluded, SEMANTICS 12.3), and whether a
%   nonlinear relation lies at or upstream of each element.

    if ischar(src) || isstring(src)
        raw = jsondecode(fileread(src));
    else
        raw = src;
    end
    A.id = '';
    if isfield(raw, 'id'), A.id = raw.id; end

    % ---- elements ----
    els = as_cell(raw.elements);
    n = numel(els);
    A.names = cell(1, n); A.band = false(1, n); A.value = nan(1, n);
    for i = 1:n
        e = els{i};
        A.names{i} = char(e.name);
        A.band(i)  = logical(e.band);
        if isfield(e, 'value') && ~isempty(e.value), A.value(i) = e.value; end
    end
    if numel(unique(A.names)) ~= n
        error('ruleaudit:input', 'duplicate element names');
    end
    A.idx = containers.Map(A.names, num2cell(1:n));

    % ---- relations ----
    A.phys   = struct('id', {}, 'target', {}, 'inputs', {}, 'form', {}, 'coeffs', {}, 'issue', {});
    A.redges = struct('id', {}, 'bounded', {}, 'bound', {});
    rels = as_cell(raw.relations);
    for k = 1:numel(rels)
        r = rels{k};
        switch r.kind
            case 'physical'
                p.id     = char(r.id);
                p.target = lookup(A, r.target);
                p.inputs = cellfun(@(x) lookup(A, x), as_cellstr(r.inputs));
                p.form   = char(r.form);
                p.coeffs = [];
                if isfield(r, 'coeffs'), p.coeffs = r.coeffs(:)'; end
                if strcmp(p.form, 'affine') && numel(p.coeffs) ~= numel(p.inputs)
                    error('ruleaudit:input', 'relation %s: %d coeffs for %d inputs', ...
                          p.id, numel(p.coeffs), numel(p.inputs));
                end
                if ~any(strcmp(p.form, {'affine', 'nonlinear', 'unknown_gain'}))
                    error('ruleaudit:input', 'relation %s: unknown form %s', p.id, p.form);
                end
                p.issue = '';
                if isfield(r, 'issue') && ~isempty(r.issue), p.issue = char(r.issue); end
                A.phys(end+1) = p;
            case 'rule_edge'
                q.id      = char(r.id);
                q.bounded = lookup(A, r.bounded);
                q.bound   = lookup(A, r.bound);
                A.redges(end+1) = q;
            otherwise
                error('ruleaudit:input', 'relation %s: unknown kind %s', r.id, r.kind);
        end
    end

    % ---- rules ----
    rl = as_cell(raw.rules);
    A.rules = struct('id', {}, 'element', {}, 'phi', {}, 'note', {});
    for k = 1:numel(rl)
        q = rl{k};
        lookup(A, q.element);
        note = '';
        if isfield(q, 'note') && ~isempty(q.note), note = char(q.note); end
        A.rules(end+1) = struct('id', char(q.id), 'element', char(q.element), ...
                                'phi', q.phi, 'note', note);
    end

    % ---- derived structure ----
    A.phys_in = cell(1, n); A.rule_in = cell(1, n);
    for k = 1:numel(A.phys),   A.phys_in{A.phys(k).target}(end+1) = k; end
    for k = 1:numel(A.redges), A.rule_in{A.redges(k).bound}(end+1) = k; end
    A.is_root   = cellfun(@isempty, A.phys_in);
    A.is_source = A.is_root & A.band;                         % [C1]

    % value limits (OQ-12): rule edges with e on the bounded side; a limit is
    % fixed if its bound is a fixed value (no band of its own)
    A.n_limits = zeros(1, n); A.limits_fixed = true(1, n);
    for k = 1:numel(A.redges)
        x = A.redges(k).bounded; b = A.redges(k).bound;
        A.n_limits(x) = A.n_limits(x) + 1;
        if A.band(b) || isnan(A.value(b)), A.limits_fixed(x) = false; end
    end

    % ancestors in the physical graph; a cycle makes Anc ill-defined (SEMANTICS 12.5)
    A.anc = cell(1, n);
    state = zeros(1, n);                                      % 0 new, 1 visiting, 2 done
    for e = 1:n, [A, state] = visit(A, e, state); end

    % a(lambda) = 0 needs every relation at or upstream to be KNOWN linear;
    % an unknown gain only drops facts, so it counts as not known linear
    nonlin = false(1, n);
    for k = 1:numel(A.phys)
        if ~strcmp(A.phys(k).form, 'affine'), nonlin(A.phys(k).target) = true; end
    end
    A.lam_zero = true(1, n);
    for e = 1:n
        A.lam_zero(e) = ~(nonlin(e) || any(nonlin & A.anc{e}));
    end

    % issues a rule on e depends on: relations targeting e or any element
    % reached backwards through rule edges (bound -> bounded) and physical
    % relations (target -> inputs)
    A.issues = cell(1, n);
    for e = 1:n
        seen = false(1, n); stack = e; txt = {};
        while ~isempty(stack)
            x = stack(end); stack(end) = [];
            if seen(x), continue; end
            seen(x) = true;
            for k = A.rule_in{x}, stack(end+1) = A.redges(k).bounded; end %#ok<AGROW>
            for k = A.phys_in{x}
                if ~isempty(A.phys(k).issue), txt{end+1} = A.phys(k).issue; end %#ok<AGROW>
                stack = [stack, A.phys(k).inputs]; %#ok<AGROW>
            end
        end
        A.issues{e} = unique(txt);
    end
end


function [A, state] = visit(A, e, state)
    if state(e) == 2, return; end
    if state(e) == 1
        error('ruleaudit:cycle', 'physical relation graph has a cycle through %s', A.names{e});
    end
    state(e) = 1;
    a = false(1, numel(A.names));
    for k = A.phys_in{e}
        for u = A.phys(k).inputs
            [A, state] = visit(A, u, state);
            a(u) = true;
            a = a | A.anc{u};
        end
    end
    A.anc{e} = a;
    state(e) = 2;
end

function i = lookup(A, name)
    name = char(name);
    if ~isKey(A.idx, name)
        error('ruleaudit:input', 'unknown element %s', name);
    end
    i = A.idx(name);
end

function c = as_cell(x)
    if iscell(x), c = x(:)';
    elseif isstruct(x), c = num2cell(x(:)');
    elseif isempty(x), c = {};
    else, error('ruleaudit:input', 'expected an array');
    end
end

function c = as_cellstr(x)
    if ischar(x), c = {x};
    elseif isstring(x), c = cellstr(x);
    elseif iscell(x), c = cellfun(@char, x(:)', 'UniformOutput', false);
    else, error('ruleaudit:input', 'expected a list of names');
    end
end
