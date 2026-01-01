function m = scope_magnitude(G_row, ctx)
%SCOPE_MAGNITUDE  What the scoping gate is actually deciding about.
%
%   m = scope_magnitude(G_row)        -- naive only
%   m = scope_magnitude(G_row, ctx)   -- naive + LP-exact
%
%   Returns a struct with BOTH readings of "how much uncertainty this
%   propagation would put into the target", so a caller can compare them and
%   so every edge can record what it was judged on:
%
%     m.naive  norm(G_row) -- the legacy gate quantity (evaluate_rule.m:38).
%              The 2-norm of the WHOLE [source, target] block, with no
%              reference to the source's constraint set. Two defects, both
%              measured in GATE_LP_GAP.md: it is dominated by rows that are
%              not the target (on a constraint_based spec-bound edge the
%              target row of F*G is identically zero, so it reports the
%              bounded quantity's own generators instead of the zero that
%              actually arrives), and it is constraint-blind.
%
%     m.exact  the LP-exact half-width of the TARGET ROW of the compound
%              forward image over { A xi = b, |xi| <= 1 }. G_row is
%              F * src_model.Z.G and src_model.Z is the source's ACCUMULATED
%              state, so this is the compound image -- everything upstream is
%              already folded into it -- read at the one row that reaches the
%              target, under the source's own coupling.
%
%   ctx fields (all optional; without ctx.row only .naive is computed):
%     ctx.row  index of the target row within G_row
%     ctx.A    source constraint matrix, columns aligned with G_row's columns
%     ctx.b    source constraint rhs
%
%   m.exact is NaN when no row was supplied, and NaN with m.status set when it
%   is undefined (OD2b): 'empty' (infeasible, including 0*xi = b ~= 0),
%   'lp_error' (the LP threw; the L1 bound is no longer substituted, and
%   m.lp_failed is set), 'shape_mismatch' (A and the row disagree in columns).
%   Otherwise m.status = 'ok'.

    m = struct('naive', 0, 'exact', NaN, 'row', NaN, ...
               'constrained', false, 'lp_failed', false, 'passthrough', false, ...
               'status', 'ok');

    if isempty(G_row)
        m.naive = 0;
        return;
    end
    m.naive = norm(G_row);

    if nargin < 2 || isempty(ctx) || ~isstruct(ctx) ...
            || ~isfield(ctx, 'row') || isempty(ctx.row)
        return;
    end
    q = ctx.row;
    if ~isnumeric(q) || ~isscalar(q) || q < 1 || q > size(G_row, 1)
        return;
    end
    m.row = q;

    row = G_row(q, :);
    q_eff = q;

    % SPEC-BOUND PASS-THROUGH (SEMANTICS.md §7.2). A constraint_based edge is a
    % BOUND, not an attenuation: build_relation_dispatch.m:164 leaves it at
    % F = I, so the target row of F*G is the identity row and carries none of
    % the source's generators. Composing it answers "nothing arrives" for every
    % certified part -- r_e = 0 on 56 of 56 part x corpus before this.
    %
    % A spec bound is a lookup on the bounded quantity and the two move 1:1, so
    % the transform across it is the pass-through, 1, and the arriving quantity
    % is the bounded quantity's own. Same substitution, same grounds, as
    % attribution already makes in query_backward_weighted>find_edge_transform.
    % Applied ONLY here, to r_e. Propagation, writeback and every propagated set
    % are untouched, and it fires only when the edge carries no cross term of
    % its own -- so a graph already patched by inject_physics_F is unchanged.
    if all(row == 0) && isfield(ctx, 'is_bound') && ~isempty(ctx.is_bound) && ctx.is_bound ...
            && isfield(ctx, 'src_row') && ~isempty(ctx.src_row) ...
            && ctx.src_row >= 1 && ctx.src_row <= size(G_row, 1)
        q_eff = ctx.src_row;
        row   = G_row(q_eff, :);
        m.passthrough = true;
    end

    A = []; b = [];
    if isfield(ctx, 'A'), A = ctx.A; end
    if isfield(ctx, 'b'), b = ctx.b; end
    % OD2b B4: rows, not isempty. An m x 0 block keeps its rows (zero
    % coefficients); a zero-row block of the wrong width is logged loudly
    % (census STOP site) and, having no rows, constrains nothing.
    if size(A, 1) > 0 && size(A, 2) == 0, A = zeros(size(A, 1), size(G_row, 2)); end
    if size(A, 1) == 0 && ~isempty(A) && size(A, 2) ~= size(G_row, 2)
        od2b_census('F36:scope_magnitude:shape0', 'zero-row A with %d columns vs G %d', size(A, 2), size(G_row, 2));
    end
    if size(A, 1) == 0, A = []; b = []; end

    % OD2b B4: emptiness is decided BEFORE the zero-row shortcut, so an empty
    % source set is undefined, not "nothing arrives" (0)
    if size(A, 1) > 0 && size(A, 2) ~= size(G_row, 2)
        % OD2b F36: a column-count mismatch is a programming error, not an
        % unconstrained set. Undefined, and loud.
        warning('mmscore:od2b:shapeMismatch', 'scope_magnitude: A has %d columns, the row %d', ...
                size(A, 2), size(G_row, 2));
        od2b_census('F36:scope_magnitude:88', 'A cols %d vs G cols %d', size(A, 2), size(G_row, 2));
        m.exact = NaN; m.status = 'shape_mismatch';
    elseif size(A, 1) > 0 && all(A(:) == 0) && any(b(:) ~= 0)
        % OD2b F32: 0*xi = b ~= 0 has no solution -- the EMPTY set, not a
        % free one. (All-zero rows with b = 0 are vacuous: unconstrained.)
        od2b_census('F32:scope_magnitude:88', 'all-zero A, max|b|=%.17g', max(abs(b(:))));
        m.exact = NaN; m.status = 'empty';
    elseif all(row == 0)
        m.exact = 0;            % nothing arrives on this row, for any xi
    elseif size(A, 1) == 0 || all(A(:) == 0)
        m.exact = sum(abs(row));          % unconstrained: L1 IS the half-width
    else
        m.constrained = true;
        try
            if isequal(mmscore.adapt.testHook('force_lp_error'), true), error('mmscore:test:forcedLpError', 'forced'); end
            m.exact = mmscore.adapt.lpMarginalRaw(G_row, A, b, q_eff) / 2;
            if isnan(m.exact), m.status = 'empty'; end      % infeasible
        catch ME
            % OD2b C4: an LP error leaves the magnitude undefined; the L1
            % bound is no longer substituted for the measured value.
            mmscore.adapt.catchLog('scope_magnitude.m:C4', struct('note', 'LP failed -> NaN (lp_error)'), ME);
            m.exact = NaN; m.status = 'lp_error';
            m.lp_failed = true;
        end
    end
    % (OD2b F33: the |exact| < 1e-12 -> 0 rounding is removed; a certified
    % tiny width is a measurement.)
end
