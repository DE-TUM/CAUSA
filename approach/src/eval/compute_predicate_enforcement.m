function [violated, detail, undefined] = compute_predicate_enforcement(results, S, elements)
%COMPUTE_PREDICATE_ENFORCEMENT  Pass-2 rule evaluation over the delivered image.
%
%   [violated, detail] = compute_predicate_enforcement(results, S, elements)
%
%   The predicate-valued generalisation of compute_attributed_enforcement.
%   That function reduces attribution to a BINARY question -- does this part
%   have at least one source with nonzero A^(k) weight -- and returns the parts
%   for which the answer is yes. This one evaluates each element's actual
%   PREDICATE against the magnitude attribution computes, and returns the
%   elements whose predicate is VIOLATED.
%
%   It is a sibling rather than an edit in place: compute_attributed_enforcement
%   is the single source of truth for method_targeted's enforcement scope and
%   RQ1's 33/33 depends on it being unchanged. The two are intended to converge;
%   they are not unified here (deliberately out of scope).
%
%   r_e and A_e(s) come from delivered_extent, i.e. from
%   query_backward_weighted's compound delivered image -- NOT from the gate's
%   per-edge magnitude, which is post-writeback and insensitive to sources
%   (SEMANTICS.md §7.4).
%
%   INPUTS
%     results  : a completed run (baseline, no pass-1 blocking)
%     S        : scoping rule. Elements are taken from S.rules and S.E_free.
%     elements : optional cell array restricting which elements to evaluate.
%
%   OUTPUTS
%     violated : cell array of element names whose predicate is NOT satisfied
%     detail   : struct array, one per evaluated element:
%                  .element .r_e .satisfied .predicate_type
%                  .per_source (source, contribution, paths_agree, n_paths)
%                  .mode .n_sources .reason
%
%   SOURCE_SPECIFIC. A source_specific rule is evaluated per SOURCE against
%   that source's own contribution A_e(s), not against the element total. That
%   is a correctness improvement over pass 1, where the gate sees one edge at a
%   time and therefore judges a source once per PATH rather than once per
%   source -- the same grouping defect the reconvergence fix corrected
%   (RECONVERGENCE_FIX.md §2). The element is violated if ANY keyed source
%   violates its own predicate.

    if nargin < 3, elements = {}; end

    violated = {};
    undefined = {};      % OD2: undefined rules, never violated, never satisfied
    detail = struct('element', {}, 'r_e', {}, 'satisfied', {}, ...
                    'predicate_type', {}, 'per_source', {}, 'mode', {}, ...
                    'n_sources', {}, 'reason', {}, 'status', {}, 'entries', {});

    targets = rule_targets(S);
    if ~isempty(elements)
        targets = intersect(targets, elements, 'stable');
    end

    for i = 1:numel(targets)
        el = targets{i};
        [r_e, per_source, info] = delivered_extent(results, el);

        d = struct('element', el, 'r_e', r_e, 'satisfied', true, ...
                   'predicate_type', '', 'per_source', per_source, ...
                   'mode', info.mode, 'n_sources', info.n_sources, 'reason', '', ...
                   'status', 'ok', 'entries', []);

        % E_free is unconditional and needs no magnitude.
        if isfield(S, 'E_free') && ismember(el, S.E_free) ...
                && ~(isfield(S,'rules') && isstruct(S.rules) && isfield(S.rules, el))
            d.predicate_type = 'E_free';
            d.satisfied = false;
            d.reason = 'declared uncertainty-free in S.E_free';
            violated{end+1} = el; %#ok<AGROW>
            detail(end+1) = d;    %#ok<AGROW>
            continue;
        end

        if ~isfield(S, 'rules') || ~isstruct(S.rules) || ~isfield(S.rules, el)
            continue;                       % no predicate for this element
        end
        pred = S.rules.(el);
        if ~isstruct(pred) || ~isfield(pred, 'type'), continue; end
        d.predicate_type = pred.type;

        if strcmp(pred.type, 'source_specific')
            % OD2 B2: entry by entry; a non-root name makes the rule
            % malformed (undefined as a whole), a root with no path is a = 0.
            if isnan(r_e), per_in = NaN; else, per_in = per_source; end
            [st, ok, T] = eval_source_specific_entries(pred, per_in, results.scenario);
            d.entries = T;
            why = strjoin(arrayfun(@(t) sprintf('%s(%s): %s', t.source, t.kind, t.result), T, 'UniformOutput', false), '; ');
        elseif isnan(r_e)
            % OD2 F2: no image could be formed -> UNDEFINED, not violated.
            st = 'undefined'; ok = false;
            why = 'no delivered image could be formed for this element';
        else
            [ok, s] = evaluate_rule(pred, [], r_e);
            st = 'ok'; if ~strcmp(s, 'ok'), st = 'undefined'; ok = false; end   % OD2 F3
            why = sprintf('r_e = %.6g', r_e);
        end
        d.status = st;
        d.satisfied = strcmp(st, 'ok') && ok;
        d.reason = why;
        if ~strcmp(st, 'ok')
            undefined{end+1} = el; %#ok<AGROW>
        elseif ~ok
            violated{end+1} = el;  %#ok<AGROW>
        end
        detail(end+1) = d;         %#ok<AGROW>
    end
end


function [ok, why] = eval_source_specific(pred, per_source)
%EVAL_SOURCE_SPECIFIC  Per-source evaluation against A_e(s).
    ok = true; parts = {};
    if ~isfield(pred, 'entries'), why = 'no entries'; return; end
    for i = 1:numel(pred.entries)
        s = pred.entries(i).source;
        idx = find(strcmp({per_source.source}, s), 1);
        if isempty(idx)
            continue;                   % that source does not reach here
        end
        a = per_source(idx).contribution;
        sat = evaluate_rule(pred.entries(i).predicate, [], a);
        parts{end+1} = sprintf('%s: A_e = %.6g -> %s', s, a, tern(sat,'ok','VIOLATED')); %#ok<AGROW>
        if ~sat, ok = false; end
    end
    if isempty(parts)
        why = 'no keyed source reaches this element';
    else
        why = strjoin(parts, '; ');
    end
end


function t = rule_targets(S)
    t = {};
    if isstruct(S) && isfield(S, 'rules') && isstruct(S.rules)
        t = fieldnames(S.rules);
        t = t(:).';
    end
    if isstruct(S) && isfield(S, 'E_free') && ~isempty(S.E_free)
        t = union(t, S.E_free, 'stable');
    end
    t = t(:).';
end

function s = tern(c,a,b), if c, s=a; else, s=b; end, end
