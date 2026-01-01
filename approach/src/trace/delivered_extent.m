function [r_e, per_source, info] = delivered_extent(results, element)
%DELIVERED_EXTENT  r_e and A_e(s) from the COMPOUND DELIVERED IMAGE.
%
%   [r_e, per_source, info] = delivered_extent(results, element)
%
%   The pass-2 quantity. Unlike the gate's per-edge magnitude (scope_magnitude,
%   retained_extent), this is read from the completed trace graph via
%   query_backward_weighted, so it is the image delivered along ALL paths from
%   the roots, reconstructed as F_compound * G_src and therefore taken BEFORE
%   andSelective writeback clips it. That is quantity (A) of SEMANTICS.md §1 --
%   what attribution adopts -- where the gate's per-edge reading is quantity (B)
%   and is insensitive to sources by construction (SEMANTICS.md §7.4).
%
%       r_e        = half-width of row d of G over { A xi = b, |xi| <= 1 }
%       per_source = the per-source contributions attribution already computes
%
%   Nothing is recomputed: G, A, b, d and the per-source weights all come from
%   query_backward_weighted's attrib_inputs and weights outputs.
%
%   OUTPUTS
%     r_e        : scalar. 0 when the element has no backward-reachable source.
%                  NaN when the image cannot be formed (target not in the
%                  combined matrix), distinguishable from a genuine 0.
%     per_source : struct array (source, contribution, paths_agree, n_paths),
%                  one entry per DISTINCT source, contributions summed over any
%                  repeated entries. Sources are distinct here by construction:
%                  query_backward_weighted groups its columns by source, so a
%                  reconvergent root appears once (RECONVERGENCE_FIX.md §2).
%     info       : struct(mode, n_sources, n_entries, d, constrained).
%
%   NOTE on source_specific. Grouping by SOURCE rather than per edge is a
%   correctness improvement, not merely a convenience: it is the same grouping
%   defect the reconvergence fix corrected. In pass 1 the gate sees one edge and
%   keys on that edge's source, so a source reaching the element along several
%   paths is judged once per path; here it is judged once per source, which is
%   what the predicate means.

    r_e = NaN;
    per_source = struct('source', {}, 'contribution', {}, 'paths_agree', {}, 'n_paths', {});
    info = struct('mode', '', 'n_sources', 0, 'n_entries', 0, 'd', [], 'constrained', false, ...
                  'status', 'ok', 'guarantee', 'guaranteed');
    % OD2 F4: a name that is not a scenario symbol has no delivered image --
    % r_e is UNDEFINED (NaN), not 0 ("nothing delivered" is for symbols only).
    if ~any(strcmp(results.scenario.symbols, element))
        info.status = 'not_a_symbol';
        return;
    end
    % OD2 decision 2 / amendment O2: a text-label element has no numeric
    % extent -- undefined, never the placeholder's 0.
    ku = find(strcmp({results.scenario.uncertainties.symbol}, element), 1);
    if ~isempty(ku) && isfield(results.scenario.uncertainties, 'non_numeric') ...
            && isequal(results.scenario.uncertainties(ku).non_numeric, true)
        info.status = 'non_numeric';
        return;
    end
    % OD2 F13: carry the not-guaranteed label of the propagation.
    if isfield(results, 'guarantee') && any(strcmp(results.guarantee.not_guaranteed, element))
        info.guarantee = 'not_guaranteed';
    end
    % OD2b B6: r_e excludes linearisation remainders -- downstream of a
    % non-linear relation it is not guaranteed
    if isfield(results, 'guarantee') && isfield(results.guarantee, 'nonlinear_upstream') ...
            && any(strcmp(results.guarantee.nonlinear_upstream, element))
        info.guarantee = 'not_guaranteed';
    end

    try
        [srcs, ~, w, inp] = query_backward_weighted(results, element);
    catch ME
        mmscore.adapt.catchLog('delivered_extent.m:44', struct( ...
            'part', element, 'note', 'query_backward_weighted threw'), ME);
        return;
    end
    if isempty(srcs) || isempty(w)
        r_e = 0;                      % no source reaches it: nothing delivered
        return;
    end

    info.mode      = w(1).mode;
    info.n_entries = numel(w);

    % ---- per-source contributions, summed over repeated entries ----
    acc = containers.Map();
    agree = containers.Map();
    npath = containers.Map();
    for k = 1:numel(w)
        s = w(k).source;
        v = w(k).weight_raw;
        if isKey(acc, s), acc(s) = acc(s) + v; else, acc(s) = v; end

        a = true;
        if isfield(w(k), 'paths_agree') && ~isempty(w(k).paths_agree)
            a = logical(w(k).paths_agree);
        end
        if isKey(agree, s), agree(s) = agree(s) && a; else, agree(s) = a; end

        np = 1;
        if isfield(w(k), 'path') && iscell(w(k).path), np = numel(w(k).path); end
        if isKey(npath, s), npath(s) = npath(s) + np; else, npath(s) = np; end
    end
    ks = keys(acc);
    for i = 1:numel(ks)
        per_source(end+1) = struct('source', ks{i}, 'contribution', acc(ks{i}), ...
                                   'paths_agree', agree(ks{i}), ...
                                   'n_paths', npath(ks{i})); %#ok<AGROW>
    end
    info.n_sources = numel(per_source);

    % ---- r_e: the whole delivered image at the element's row ----
    if isempty(inp.G) || isempty(inp.d) || inp.d > size(inp.G, 1)
        return;                       % leaves r_e NaN
    end
    info.d = inp.d;
    row = inp.G(inp.d, :);
    % OD2b B4: rows, not isempty -- an m x 0 block keeps its rows
    if size(inp.A, 1) > 0 && size(inp.A, 2) == 0, inp.A = zeros(size(inp.A, 1), size(inp.G, 2)); end
    % OD2b B4: emptiness is decided BEFORE the zero-row shortcut, so an empty
    % set whose row is zero is undefined, not "nothing arrives" (0)
    if size(inp.A, 1) > 0 && all(inp.A(:) == 0) && any(inp.b(:) ~= 0)
        % OD2b F32 twin (changed by decision, whether or not it fires): a lone
        % 0*xi = b ~= 0 row -- e.g. andSelective's empty marker on a target
        % with no rows of its own -- is the EMPTY set. r_e is undefined, never
        % the full L1 width of an unconstrained reading.
        od2b_census('F32:delivered_extent:113', 'part=%s all-zero A, max|b|=%.17g', element, max(abs(inp.b(:))));
        info.status = undecided_relabel(results, element, 'empty');
        return;                       % r_e stays NaN
    end
    if all(row == 0)
        r_e = 0;
        return;
    end
    if size(inp.A, 1) == 0 || all(inp.A(:) == 0)
        r_e = sum(abs(row));
    else
        info.constrained = true;
        try
            if isequal(mmscore.adapt.testHook('force_lp_error'), true), error('mmscore:test:forcedLpError', 'forced'); end
            r_e = mmscore.adapt.lpMarginalRaw(inp.G, inp.A, inp.b, inp.d) / 2;
            if isnan(r_e), info.status = undecided_relabel(results, element, 'empty'); end
        catch ME
            % OD2b C4: the L1 bound is a sound over-approximation, but reported
            % as r_e it stands in for the measured value. Undefined instead.
            mmscore.adapt.catchLog('delivered_extent.m:C4', struct( ...
                'part', element, ...
                'note', 'LP failed -> NaN (lp_error)'), ME);
            r_e = NaN; info.status = 'lp_error';
            return;
        end
    end
    if ~isnan(r_e) && abs(r_e) < 1e-12 && r_e ~= 0                   % OD2b census (no-op by default)
        od2b_census('F33:delivered_extent:126', 'part=%s snapped %.17g', element, r_e);
    end
    if ~isnan(r_e) && abs(r_e) < 1e-12, r_e = 0; end
end
