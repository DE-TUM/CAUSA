function [Z_out, st] = andSelective(Z1, Z2, declared_dims, mode)
%MMSCORE.ADAPT.ANDSELECTIVE  iFS-core port of SEAMS and_selective onto mms.rep.CZ.
%
%   Z_out = mmscore.adapt.andSelective(Z1, Z2, declared_dims)
%   [Z_out, st] = ...   st: 'ok' | 'empty' | 'solver_failed' (OD2b C3)
%
%   st separates the two meanings of the empty marker (the row 0*xi = 1, kept
%   as the representation): 'empty' when lp_dim_halfwidth DECIDED the image
%   infeasible on a declared dim, 'solver_failed' when it could not decide
%   ('solver_fail', 'no_dim'). runScenario records it on the writeback, and
%   results.guarantee.undecided carries 'solver_failed' downstream so that no
%   empty / infeasible count includes it (eval_fix/od2b/PREREG.md §1.1).
%
%   Z1 is the TARGET's prior state, Z2 the INCOMING image, both mms.rep.CZ over
%   the same ambient dim n. The target is restricted to the image's EXACT EXTENT
%   on each live declared dimension. The image's generator and constraint blocks
%   are NOT appended, so correlations with undeclared dimensions are not carried.
%
%   THIS IS NO LONGER SEAMS's and_selective, and the divergence is deliberate.
%   SEAMS (and this adapter until now) appended the image's columns and one
%   coupling row per declared dim, G1(d,:).xi_1 - G2(d,:).xi_2 = c2(d) - c1(d).
%   Three measured problems, in the order they were found:
%
%     1. On a dimension the target does not own, G1(d,:) is all zero and the row
%        reads 0.xi_1 - G2(d,:).xi_2 = 0, pinning the INCOMING generators to
%        zero. It collapsed the reconvergent diamond's x2 to the point 20 where
%        the joint-exact answer is [16,24], and clipped 113 of 444 corpus
%        writeback events to points. Fixed by the declared-dim skip below.
%     2. runScenario then stripped the image's constraint block before the call,
%        so the coupling saw only the generator box hull. With (1) fixed this
%        surfaced as total loss of coupling at merge nodes: x4 = [20,100], its
%        bare native band.
%     3. Keeping the block fixed the diamond but made the representation double
%        per writeback -- 70 -> 142 -> ... -> 3374 rows, 5056 columns on v2
%        automotive alone, 4.8 GB, and no compaction could reduce it because
%        every block measured FULL RANK (rank == rows, 0 duplicates,
%        0 rank-redundant rows).
%
%   Extent coupling settles all three: exact on the diamond, sound everywhere
%   (a superset of the true projection gives a superset of the true
%   intersection), tighter than the hull because the LP honours A2, and O(events)
%   in size -- one row and at most one slack column per live declared dim.
%
%   Trail: paper/icsa2027/WRITEBACK_FIX.md, ADAPTER_FIDELITY.md, COMPACTION.md.
%
%   Phase-0 note, still true and still the reason native intersect is not used:
%   mms.rep.CZ.intersect couples ALL n rows, so it over-pins any dimension the
%   image does not touch. Measured on v1 deltaiot step 1, dim 12 = SNR_m10_m6:
%   L.G = [5 0 0 0 0], image G = 0, the row becomes 5.xi = 0. No id alignment
%   changes that. This adapter must never be replaced by native intersect.

    st = 'ok';
    c1 = Z1.c; G1 = Z1.G; A1 = Z1.A; b1 = Z1.b;
    c2 = Z2.c; G2 = Z2.G; A2 = Z2.A; b2 = Z2.b;

    n  = size(c1, 1);
    p1 = size(G1, 2);
    p2 = size(G2, 2);
    p  = p1 + p2;

    if isempty(A1), A1 = zeros(0, p1); b1 = zeros(0, 1); end
    if isempty(A2), A2 = zeros(0, p2); b2 = zeros(0, 1); end
    m1 = size(A1, 1);
    m2 = size(A2, 1);

    c_out = c1;
    % FACTOR IDENTITY. G_out starts as G1, so the target's own columns keep
    % their ids. Slack columns are genuinely new factors and get fresh ids.
    % The zero-column removal below then needs an EXPLICIT column map -- a
    % count check cannot see it, because the append and the delete can cancel.
    ids_out = ids_of(Z1, p1);
    declared_dims = declared_dims(:)';
    n_decl = numel(declared_dims);

    % ---- which declared dimensions may carry a coupling row ----
    % mode 'strict'         : every declared dimension (the original behaviour)
    % mode 'target_carried' : skip a declared dimension whose row in Z1 is
    %                         all-zero, i.e. one the TARGET does not represent.
    %
    % WHY THE SKIP EXISTS. declared_dims is the declared PAIR - the source
    % symbol's row and the target symbol's row. Models are embedded into the
    % common ambient space, so a model carries zero rows for every symbol it
    % does not own. Coupling such a row does not say "the two sets agree
    % there": G1(d,:) is all zero, so the row reads
    %     0.xi_1 - G2(d,:).xi_2 = c2(d) - c1(d)
    % which forces the INCOMING image's generators at d to vanish. On the
    % reconvergent diamond that is exactly what collapsed x2 to the single
    % point 20 instead of the joint-exact [16,24]: the row for the source
    % dimension x1, which the target model M2 does not own, pinned the
    % incoming root generator to zero.
    %
    % KNOWN LIMITATION, and it is a real one. An all-zero row cannot be told
    % apart here from a dimension the target DOES own and models as exactly
    % c1(d). In that case the as-is row is right and pinning the image is the
    % correct intersection. Ownership is known to model_aggregation, not to
    % this adapter, so distinguishing the two needs the caller to narrow
    % declared_dims. See paper/icsa2027/WRITEBACK_FIX.md.
    if nargin < 4 || isempty(mode)
        mode = getenv('MMSCORE_WB_MODE');
        if isempty(mode), mode = 'target_carried'; end
    end
    keep = true(1, n_decl);
    switch mode
        case 'strict'
            % keep all
        case 'target_carried'
            for k = 1:n_decl
                if all(abs(G1(declared_dims(k), :)) < 1e-15), keep(k) = false; end
            end
        otherwise
            error('mmscore:andSelective:badMode', 'unknown writeback mode %s', mode);
    end
    dd = declared_dims(keep);
    n_keep = numel(dd);

    % ================= EXTENT COUPLING =================
    % The target is coupled to the incoming image's EXACT EXTENT on each live
    % declared dimension, as an interval constraint on the target's OWN
    % generators. The image's generator and constraint blocks are not appended,
    % so correlations with undeclared dimensions are not carried.
    %
    % WHY, in one line each:
    %   sound      -- [lo_d, hi_d] is the exact projection of the image onto d,
    %                 so constraining the target to it yields exactly the
    %                 intersection on d and a SUPERSET off d. Never tighter than
    %                 the truth, which is what the stripped hull could not
    %                 promise and what the full append bought at exponential cost.
    %   tighter    -- the stripped hull used sum|G2(d,:)|, the box over the
    %                 image's generators, ignoring A2. The LP here honours A2.
    %   bounded    -- one row and at most one column per live declared dim per
    %                 event, so O(events), not the doubling the full append gave
    %                 (70 -> 142 -> ... -> 3374 rows on v2 automotive alone).
    %
    % REPRESENTATION. A constrained zonotope carries equalities only, so an
    % interval needs one slack generator:
    %       lo <= c1(d) + G1(d,:).xi_1 <= hi
    %   <=>  exists s in [-1,1] :  G1(d,:).xi_1 - hw.s = mid - c1(d)
    % with mid = (lo+hi)/2, hw = (hi-lo)/2. The slack column is ZERO in G_out,
    % so it enables the inequality without contributing any extent of its own.
    % When hw = 0 the interval is a point and the row is appended as a plain
    % EQUALITY with no slack column -- not as a zero-width interval, which would
    % add a column that can only take the value 0.
    A_out = A1;          % the target's own block, untouched
    b_out = b1;
    G_out = G1;          % NO image generators appended
    n_slack = 0;
    img = struct('c', c2, 'G', G2, 'A', A2, 'b', b2);

    for k = 1:n_keep
        d = dd(k);
        % Step 1: the image's exact extent on d, over its FULL feasible set.
        % lp_dim_halfwidth takes the constraint block as given (it drops only
        % vacuous rows, and decides 0.xi = beta ~= 0 as infeasible exactly), so
        % the extent is the constrained one, not the generator hull.
        [hw_d, lo_d, hi_d, st_d] = lp_dim_halfwidth(img, d);
        fs = mmscore.adapt.testHook('force_writeback_status');   % test only (OD2b C3); [] in production
        if ischar(fs), st_d = fs; end

        if ~strcmp(st_d, 'ok')
            od2b_census('C3:andSelective:148', 'lp_dim_halfwidth status=%s dim=%d', st_d, d);
            if strcmp(st_d, 'infeasible'), st = 'empty'; else, st = 'solver_failed'; end
            % Step 3: the image has no extent on d because its feasible set is
            % empty (or the solver could not decide it). The writeback result is
            % EMPTY, with a certificate that survives every downstream
            % consumer -- never zero, never the unconstrained target.
            %
            % NOT mms.rep.CZ.emptySet: cora() renders that as
            % conZonotope(zeros(n,1), zeros(n,0)), a POINT AT THE ORIGIN, which
            % is precisely the substitution that let SEAMS propagate the brake
            % caliper through a set it had already found empty. An explicit
            % 0.xi = 1 row is infeasible to every LP that touches it, and
            % dedupConstraints is documented to always retain it.
            pAll = size(G_out, 2) + n_slack;
            A_out = [A_out, zeros(size(A_out, 1), n_slack)];
            A_out = [A_out; zeros(1, pAll)];
            b_out = [b_out; 1];
            G_out = [G_out, zeros(n, n_slack)];
            ids_out = fit_ids(ids_out, size(G_out, 2));
            Z_out = mmscore.adapt.toCZ(c_out, G_out, A_out, b_out, ids_out);
            return;
        end

        row = zeros(1, size(A_out, 2));
        row(1:p1) = G1(d, :);
        if hw_d <= 0
            % a point: equality, no slack column
            A_out = [A_out; row];
            b_out = [b_out; lo_d - c1(d)];
        else
            % an interval: one slack column, zero in G_out
            n_slack = n_slack + 1;
            A_out = [A_out, zeros(size(A_out, 1), 1)];
            row   = [row, -hw_d];
            A_out = [A_out; row];
            b_out = [b_out; (lo_d + hi_d) / 2 - c1(d)];
            G_out = [G_out, zeros(n, 1)];
            ids_out = [ids_out, mmscore.adapt.freshIds(1)]; %#ok<AGROW>
        end
    end

    % Remove trivial rows (all-zero A row with zero b) — matches SEAMS.
    trivial = all(abs(A_out) < 1e-15, 2) & abs(b_out) < 1e-15;
    A_out(trivial, :) = [];
    b_out(trivial)    = [];

    % Remove zero columns (zero in both G_out and A_out) — matches SEAMS.
    % ZERO COLUMNS ARE KEPT. Removing a column that is zero in both G and A is
    % locally harmless -- it carries nothing -- but it changes the model's
    % generator COUNT, and constraint blocks built elsewhere against the previous
    % width are not narrowed with it. The next relation then sees A and G
    % disagreeing, and the widths drift by one per relation.
    %
    % Measured: on automotive/T_motor_max (v2, base), zeroing 1, 2, 3 or 4 of its
    % 5 sources gives 0 relation errors; zeroing all 5 gives
    % 'CP_TCOOL3: A must be m x 5'. The trigger is every source of a model
    % reaching zero, which is exactly the full-removal endpoint the ranking sweep
    % and every k = 0 re-propagation rely on. The pre-fix census caught the
    % cascade: up to 8 relations silently skipped in one run, on a run that still
    % produced a result feeding a published table.
    %
    % Keeping the column is sound: a column zero in both G and A contributes
    % nothing to the set, so the set is unchanged, and the width invariant holds
    % everywhere. MMSCORE_DROP_ZERO_COLS=1 restores the old behaviour for
    % comparison only.
    if strcmp(getenv('MMSCORE_DROP_ZERO_COLS'), '1')
        zero_cols = all(abs(G_out) < 1e-15, 1) & all(abs(A_out) < 1e-15, 1);
        if any(zero_cols)
            mmscore.adapt.dropCounter(sum(zero_cols), declared_dims);
        end
        G_kept = G_out;
        ids_kept = fit_ids(ids_out, size(G_out, 2));
        G_out(:, zero_cols) = [];
        A_out(:, zero_cols) = [];
        ids_out = ids_kept(~zero_cols);      % the explicit column map
        mmscore.adapt.checkColumnMap('andSelective/zero-col', G_kept, ids_kept, ...
                                    G_out, ids_out, [], []);
    end

    pOut = size(G_out, 2);
    if isempty(A_out), A_out = zeros(0, pOut); b_out = zeros(0, 1); end

    % ---- constraint compaction, the core's own way ----
    % Once runScenario stopped stripping the operand's constraint block, rows
    % ACCUMULATE across successive writebacks with nothing removing them. On v2
    % that was fatal: 7-9 GB resident and >75 min for a partial run.
    %
    % This is the core's routine, not a new one. mms.internal.dedupConstraints
    % is what the core applies at its own constraint-appending points --
    % +prop/compatibility.m:99 right after stacking, and inside CZ.intersect
    % itself. mmscore.adapt.andSelective was the one assembly point that never
    % called it.
    %
    % WHAT IT REMOVES, exactly, and no more:
    %   * vacuous 0*xi = 0 rows;
    %   * rows that are EXACT SCALAR MULTIPLES of a retained representative,
    %     confirmed by a local pairwise check -- its header is explicit that
    %     there is "no rank reasoning".
    % It does NOT remove linearly dependent rows in general and does NOT do
    % rank reduction, so it cannot enlarge the set. It ALWAYS retains a
    % 0*xi = beta (beta != 0) row, the emptiness certificate, because dropping
    % that could turn an empty set into a consistent one.
    %
    % The feasible set in xi is therefore preserved exactly, by construction
    % rather than within a tolerance. Stage 2 verifies that empirically on
    % every writeback event by comparing the half-width in every dimension.
    %
    % ids: dedupConstraints reads ids ONLY to key row signatures and edits rows
    % only -- it never mints and never touches columns. Column positions are a
    % valid injective labelling within this single call, so 1:pOut is passed.
    % Nothing downstream reads these as identities.
    % MMSCORE_NO_COMPACT=1 skips it. That exists so the before/after numbers in
    % paper/icsa2027/COMPACTION.md can be taken in one session; it is a
    % measurement toggle, not a supported mode.
    if size(A_out, 1) > 0 && ~strcmp(getenv('MMSCORE_NO_COMPACT'), '1')
        [A_out, b_out] = mms.internal.dedupConstraints(A_out, b_out, 1:pOut);
    end
    if isempty(A_out), A_out = zeros(0, pOut); b_out = zeros(0, 1); end

    ids_out = fit_ids(ids_out, size(G_out, 2));
    Z_out = mmscore.adapt.toCZ(c_out, G_out, A_out, b_out, ids_out);
end

function ids = ids_of(Z, p)
%IDS_OF  The operand's factor ids, or fresh ones if it carries none.
    ids = [];
    try, ids = Z.ids(:)'; catch, end
    if numel(ids) ~= p, ids = mmscore.adapt.freshIds(p); end
end

function ids = fit_ids(ids, width)
%FIT_IDS  Top up with fresh ids when columns were appended outside the tracked
%   path. Never truncates: a shortfall means real new columns, and silently
%   reusing an id would alias two distinct factors.
    ids = ids(:)';
    if numel(ids) < width
        ids = [ids, mmscore.adapt.freshIds(width - numel(ids))];
    elseif numel(ids) > width
        error('mmscore:andSelective:IdWidth', ...
            '%d ids tracked for %d columns; ids must never outnumber columns.', ...
            numel(ids), width);
    end
end
