function [r, rinfo] = taylm_remainder(rel, symbols, c_global, widths, id_pairs)
%TAYLM_REMAINDER  Sound linearization-remainder bound via CORA Taylor models.
%
%   [r, rinfo] = taylm_remainder(rel, symbols, c_global, widths)
%
%   Delegates the remainder computation to CORA's `taylm` (Taylor model) class —
%   i.e. to the established conservative-linearization method (Althoff, Stursberg,
%   Buss, CDC 2008, the founding method of CORA) — instead of the retired
%   grid-based bound. It is therefore SOUND for any differentiable g, including
%   the transcendental relations (sin/exp/log) the old operator whitelist
%   rejected; the Lagrange remainder is bounded by CORA via interval arithmetic,
%   with no per-class proof.
%
%   MECHANISM
%     Each INVOLVED element (in the expression, nonzero width) becomes an
%     ORDER-1 Taylor-model variable over its native range [c-w, c+w]; all other
%     tokens stay resolved scalars (centres, g, pi, declared constants). The RHS
%     is evaluated in that workspace via taylm operator overloading. At order 1
%     the polynomial part IS the first-order (affine) map the dispatch uses, so
%     the model's remainder is a sound interval enclosure of g - g_lin over the
%     box. r is the symmetric half-width covering that remainder (conservative if
%     the remainder is asymmetric), matching the "⊕ r·e_tgt" inflation convention.
%
%   RETURNS
%     r = 0    linear relation (exact affine — the first-order map is exact)
%     r > 0    genuine nonlinearity, sound remainder bound
%     r = NaN  no sound bound: unknown name in the expression (the parser
%              raises mmscore:expr:unknownName; the relation is undefined),
%              unparseable expression, or taylm failed. The caller labels this
%              'not_guaranteed' and re-prompts the engineer.
%
%   NOTE ON MULTI-SOURCE RELATIONS: the bound is over the full box of involved
%   elements; each per-source relation of a multi-source expression adds the full
%   remainder — doubly conservative, still sound (unchanged from before).

    r = NaN;
    rinfo = struct('reason', '', 'involved', {{}}, 'method', 'taylm', 'order', 1);

    if ~isfield(rel, 'expression') || isempty(rel.expression)
        rinfo.reason = 'no_expression';
        return;
    end
    % v21 label post-pass: corpus expressions are in element-id space; resolve
    % the ids into symbols (id_pairs = {id, symbol}; omitted = previous behaviour)
    if nargin >= 5 && ~isempty(id_pairs)
        rel.expression = resolve_element_ids(rel.expression, symbols, id_pairs);
    end

    try
        prep = prepare_expr_eval(rel.expression, symbols, c_global);
    catch ME
        % Only an unknown name is converted (unknown_names rethrows anything
        % else): the expression rests on a token that is not a scenario element
        % or known constant, so the relation is undefined here. No sound bound,
        % and nothing is evaluated; re-prompt.
        rinfo.reason = sprintf('unresolved_params: %s', strjoin(unknown_names(ME), ','));
        return;
    end
    if ~prep.ok
        rinfo.reason = 'unparseable_expression';
        return;
    end

    % Involved elements with nonzero width span the box.
    box_idx = prep.involved_idx(widths(prep.involved_idx) > 0);
    k = numel(box_idx);
    rinfo.involved = symbols(box_idx);
    if k == 0
        r = 0;   % constant/deterministic expression — linearization is exact
        return;
    end
    % LABELS_PREREG.md amendment 1 (user, option 1): a stored form that is a
    % polynomial of degree <= 1 in the involved symbols, decided exactly from the
    % syntax, has remainder 0 and the Taylor model is not called (CORA's taylm
    % moves linear terms below its coefficient tolerance into the remainder).
    % Anything else, including a form the parser does not recognise, runs the
    % Taylor model exactly as before.
    try
        deg = expr_degree(prep.rhs_safe, cellfun(@make_safe_name, prep.involved, 'UniformOutput', false));
    catch
        deg = NaN;
    end
    if deg <= 1
        r = 0;
        rinfo.method = 'symbolic_affine';
        rinfo.lo = 0; rinfo.hi = 0; rinfo.lo_raw = 0; rinfo.hi_raw = 0; rinfo.delta = 0;
        return;
    end
    if k > 8
        % Interval-arithmetic Taylor models stay cheap (no 3^k blow-up) but get
        % loose in very high dimension; guard against pathological expressions.
        rinfo.reason = 'too_many_involved_elements';
        return;
    end

    % OD2b B6: no corner screen (it declared "affine" from the 2^k corners only,
    % which is not a proof: sin(2*pi*x)^2 on [-1, 1] passed) and no clamp of
    % small remainders to 0. The Taylor model decides; a linear expression has
    % an exactly zero Taylor remainder.
    rinfo.lo_raw = NaN; rinfo.hi_raw = NaN; rinfo.delta = NaN; rinfo.lo = NaN; rinfo.hi = NaN;
    try
        % Build the Taylor-model workspace: involved elements -> order-1 taylm
        % variables over their native ranges; everything else stays scalar.
        ws = prep.ws;
        for i = 1:k
            gi = box_idx(i);
            nm = make_safe_name(symbols{gi});
            lo = c_global(gi) - widths(gi);
            hi = c_global(gi) + widths(gi);
            ws.(nm) = taylm(interval(lo, hi), 1, nm);
        end

        t = eval_in_ws(prep.rhs_safe, ws);

        if ~isa(t, 'taylm')
            % Expression collapsed to a constant/linear double -- exact.
            r = 0;
            rinfo.lo = 0; rinfo.hi = 0; rinfo.lo_raw = 0; rinfo.hi_raw = 0; rinfo.delta = 0;
            return;
        end

        rem = t.remainder;                              % interval
        lo_raw = infimum(rem); hi_raw = supremum(rem);
        if ~isfinite(lo_raw) || ~isfinite(hi_raw)
            rinfo.reason = 'nonfinite_remainder';
            return;
        end
        if lo_raw == 0 && hi_raw == 0
            r = 0;
            rinfo.lo = 0; rinfo.hi = 0; rinfo.lo_raw = 0; rinfo.hi_raw = 0; rinfo.delta = 0;
            return;
        end
        % pre-registered relative safety inflation (phase2 DESIGN safeguard 1):
        % M = |g_c| + sum_j |coef_j| + max(|lo|,|hi|) in the normalised variables
        M = sum(abs(t.coefficients)) + max(abs(lo_raw), abs(hi_raw));
        [r, rinfo] = inflate(rinfo, lo_raw, hi_raw, M);
        return;
    catch ME
        rinfo.reason = sprintf('taylm_failed: %s', ME.message);
    end

    % OD2b B6: outside CORA's Taylor-model function set (min, max, abs, ...):
    % bound g - linear over the input box by outward-rounded interval
    % arithmetic. The linear part is the dispatch's own: g(c) and the same
    % central-difference coefficients (try_eval_jacobian).
    try
        grad = zeros(1, k); wv = zeros(1, k);
        wsb = prep.ws; wsc = prep.ws;
        for i = 1:k
            gi = box_idx(i); nm = make_safe_name(symbols{gi});
            [a, ~] = try_eval_jacobian(rel.expression, symbols, c_global, gi, symbols{gi});
            if isnan(a), error('mmscore:remainder:noSlope', 'no slope for %s', symbols{gi}); end
            grad(i) = a; wv(i) = widths(gi);
            wsb.(nm) = oiv.out(c_global(gi) - widths(gi), c_global(gi) + widths(gi), 1);
            wsc.(nm) = oiv(c_global(gi));
        end
        Gb = oiv(eval_in_ws(prep.rhs_safe, wsb));      % g over the box
        G0 = oiv(eval_in_ws(prep.rhs_safe, wsc));      % g(c), enclosed
        Lb = G0;
        for i = 1:k
            Lb = Lb + oiv(grad(i)) * oiv(-wv(i), wv(i));
        end
        R = Gb - Lb;
        g0 = (G0.lo + G0.hi) / 2;
        M = abs(g0) + sum(abs(grad .* wv)) + max(abs(R.lo), abs(R.hi));
        [r, rinfo] = inflate(rinfo, R.lo, R.hi, M);
        rinfo.method = 'interval';
        rinfo.g0 = g0; rinfo.grad = grad; rinfo.box = [c_global(box_idx(:))' - wv; c_global(box_idx(:))' + wv];
        rinfo.reason = '';
    catch ME2
        rinfo.reason = sprintf('%s; interval_failed: %s', rinfo.reason, ME2.message);
        r = NaN;
    end
end

function [r, rinfo] = inflate(rinfo, lo_raw, hi_raw, M)
%INFLATE  Pre-registered relative safety inflation (phase2-design DESIGN.md,
%   safeguard 1; OD2b B6): [lo - delta, hi + delta], delta = 1e-12 * M.
    delta = 1e-12 * M;
    rinfo.lo_raw = lo_raw; rinfo.hi_raw = hi_raw; rinfo.delta = delta;
    rinfo.lo = lo_raw - delta; rinfo.hi = hi_raw + delta;
    r = max(abs(rinfo.lo), abs(rinfo.hi));
end


function taylm__val = eval_in_ws(taylm__rhs, taylm__ws)
%EVAL_IN_WS  Evaluate a safe RHS string with variables (scalars or taylm objects)
%   bound from a workspace struct. Assigns the actual objects (not stringified
%   numerics) so taylm operator overloading builds the Taylor model. Obscure
%   local names avoid collision with element safe-names.
    taylm__names = fieldnames(taylm__ws);
    for taylm__i = 1:numel(taylm__names)
        eval([taylm__names{taylm__i} ' = taylm__ws.(taylm__names{taylm__i});']);
    end
    if contains(taylm__rhs, 'result_')
        eval([taylm__rhs ';']);
        taylm__val = result_;
    else
        taylm__val = eval(taylm__rhs);
    end
end
