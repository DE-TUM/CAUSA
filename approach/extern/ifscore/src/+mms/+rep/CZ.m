classdef CZ
% CZ - constrained zonotope <c,G,A,b> over R^n (spec paper Def. 3) with the
% generator-identity layer (design rule 3): ids is a 1xgamma int64 row, one
% identity per generator column, shareable across sets session-wide.
%
% Immutable value class (API.md 0). Exactness discipline (B3): no operation
% here reduces, merges, or drops generators or constraints.
%
% CORA reuse: affine images delegate to CORA's conZonotope arithmetic
% (mtimes/plus); intersect mirrors CORA conZonotope/and_'s exact assembly
% [Scott et al. 2016] but WITHOUT its trailing compact_ step, which deletes
% zero generators/rows and would violate (B3) and the identity layer.
% LP-based semantics (emptiness, support) are delegated to CORA via cora()
% by mms.decide (Phase 2).

    properties (SetAccess = immutable)
        c   double  % n x 1 center
        G   double  % n x gamma generators
        A   double  % m x gamma constraint matrix
        b   double  % m x 1 constraint rhs
        ids int64   % 1 x gamma generator identities
    end
    properties (SetAccess = immutable, Hidden)
        emptyFlag logical = false  % distinguished syntactic empty set
    end
    properties (Dependent)
        n     % ambient dimension
        nGen  % gamma
        nCon  % m
    end

    methods
        function obj = CZ(c, G, A, b, ids, emptyFlag)
            narginchk(2, 6);
            if ~(isnumeric(c) && isreal(c) && (isempty(c) || iscolumn(c)))
                error('mms:dimension_mismatch', 'c must be a real column vector.');
            end
            c = double(c);
            n = size(c, 1);
            if ~(isnumeric(G) && isreal(G)) || size(G, 1) ~= n
                error('mms:dimension_mismatch', ...
                    'G must be %d x gamma (rows must match the center).', n);
            end
            G = double(G);
            gamma = size(G, 2);

            if nargin == 2
                % trivial-constraint form, legal only for gamma == 0
                if gamma ~= 0
                    error('mms:invalid_ids', ...
                        'The 2-argument form is only legal for zero generators; pass ids.');
                end
                A = zeros(0, 0);
                b = zeros(0, 1);
                ids = zeros(1, 0, 'int64');
            else
                narginchk(5, 6);
            end

            if ~(isnumeric(A) && isreal(A)) || size(A, 2) ~= gamma
                error('mms:dimension_mismatch', ...
                    'A must be m x %d (columns must match the generators).', gamma);
            end
            m = size(A, 1);
            if ~(isnumeric(b) && isreal(b)) || ~isequal(size(b), [m 1])
                error('mms:dimension_mismatch', 'b must be %d x 1.', m);
            end

            if ~isnumeric(ids) || ~isequal(size(ids), [1 gamma]) ...
                    || any(mod(double(ids), 1) ~= 0)
                error('mms:invalid_ids', 'ids must be a 1 x %d integer row.', gamma);
            end
            ids = int64(ids);
            if any(ids <= 0)
                error('mms:invalid_ids', 'ids must be positive.');
            end
            if numel(unique(ids)) ~= gamma
                error('mms:invalid_ids', 'ids must be unique within a set.');
            end

            obj.c = c; obj.G = double(G); obj.A = double(A);
            obj.b = double(b); obj.ids = ids;
            if nargin == 6
                obj.emptyFlag = logical(emptyFlag);
            end
        end

        function v = get.n(obj),    v = size(obj.c, 1); end
        function v = get.nGen(obj), v = size(obj.G, 2); end
        function v = get.nCon(obj), v = size(obj.A, 1); end

        function tf = isEmptyRep(obj)
            % syntactic emptiness flag (API.md 2.1); semantic emptiness is
            % mms.decide.isEmpty
            tf = obj.emptyFlag;
        end

        function czo = cora(obj)
            % CORA view of this set (identity layer stripped); used for
            % delegation to CORA's conZonotope machinery.
            if obj.nCon == 0
                czo = conZonotope(obj.c, obj.G);
            else
                czo = conZonotope(obj.c, obj.G, obj.A, obj.b);
            end
        end

        function Zi = affineImage(obj, F, f)
            % Eq. 2 — sigma(Z) = F*Z (+) {f}; exact, ids carried, no minting.
            % Delegates the arithmetic to CORA (conZonotope mtimes/plus).
            if ~(isnumeric(F) && isreal(F)) || size(F, 2) ~= obj.n
                error('mms:dimension_mismatch', ...
                    'F must have %d columns.', obj.n);
            end
            if ~isequal(size(f), [size(F, 1) 1])
                error('mms:dimension_mismatch', ...
                    'f must be %d x 1.', size(F, 1));
            end
            if obj.emptyFlag
                Zi = mms.rep.CZ.emptySet(size(F, 1));
                return;
            end
            % Delegation safety (verified against CORA v2025.2.0 sources,
            % 2026-08-05): conZonotope/mtimes numeric path is exactly
            % c = M*c, G = M*G and conZonotope/plus numeric-column path is
            % c = c + f — no compact_, no column reordering — so generator
            % count and column order survive and ids stay aligned.
            res = F * cora(obj) + f;                  % CORA arithmetic
            [Ares, bres] = mms.rep.CZ.fixEmptyCon(res.A, res.b, obj.nGen);
            Zi = mms.rep.CZ(res.c, res.G, Ares, bres, obj.ids);
        end

        function Z3 = intersect(obj, other)
            % design rule 2 — exact element-matched intersection: identity-
            % aware column alignment, stacked constraints, ONE coupling block
            % per intersection. Assembly as in CORA conZonotope/and_
            % [Scott et al. 2016], without the compact_ reduction (B3).
            if ~isa(other, 'mms.rep.CZ') || obj.n ~= other.n
                error('mms:dimension_mismatch', ...
                    'intersect requires two CZ over the same space.');
            end
            mms.instr.bump('intersect');   % category 3: intersection
            if obj.emptyFlag || other.emptyFlag
                Z3 = mms.rep.CZ.emptySet(obj.n);
                return;
            end
            [idsU, locs] = mms.internal.unionIds({obj.ids, other.ids});
            gU = numel(idsU);
            G1p = zeros(obj.n, gU);   G1p(:, locs{1}) = obj.G;
            G2p = zeros(obj.n, gU);   G2p(:, locs{2}) = other.G;
            A1p = zeros(obj.nCon, gU);   A1p(:, locs{1}) = obj.A;
            A2p = zeros(other.nCon, gU); A2p(:, locs{2}) = other.A;
            A3 = [A1p; A2p; G1p - G2p];
            b3 = [obj.b; other.b; other.c - obj.c];
            % v1.1 (Phase 6): emission-time constraint-signature dedup -
            % edits rows only, never mints, preserves the exact feasible set
            [A3, b3] = mms.internal.dedupConstraints(A3, b3, idsU);
            Z3 = mms.rep.CZ(obj.c, G1p, A3, b3, idsU);
        end

        function Zs = stack(varargin)
            % Cartesian product over the joint parameter space (Def. 5):
            % shared IDs share one coefficient column, unshared stack
            % block-diagonally; no minting.
            sets = varargin;
            for i = 1:numel(sets)
                if ~isa(sets{i}, 'mms.rep.CZ')
                    error('mms:dimension_mismatch', ...
                        'stack expects CZ operands.');
                end
            end
            ns = cellfun(@(Z) Z.n, sets);
            if any(cellfun(@(Z) Z.emptyFlag, sets))
                Zs = mms.rep.CZ.emptySet(sum(ns));
                return;
            end
            [idsU, locs] = mms.internal.unionIds( ...
                cellfun(@(Z) Z.ids, sets, 'UniformOutput', false));
            gU = numel(idsU);
            cAll = []; GAll = []; AAll = zeros(0, gU); bAll = zeros(0, 1);
            for i = 1:numel(sets)
                Zi = sets{i};
                Gp = zeros(Zi.n, gU);    Gp(:, locs{i}) = Zi.G;
                Ap = zeros(Zi.nCon, gU); Ap(:, locs{i}) = Zi.A;
                cAll = [cAll; Zi.c];     %#ok<AGROW>
                GAll = [GAll; Gp];       %#ok<AGROW>
                AAll = [AAll; Ap];       %#ok<AGROW>
                bAll = [bAll; Zi.b];     %#ok<AGROW>
            end
            [AAll, bAll] = mms.internal.dedupConstraints(AAll, bAll, idsU);
            Zs = mms.rep.CZ(cAll, GAll, AAll, bAll, idsU);
        end

        function Zp = preimage(obj, F, f, Ztgt)
            % Def. 8 step 3 — constrained preimage Zsrc ∩ sigma^{-1}(Ztgt),
            % SVD co-range construction for rank-deficient F (App. H.2);
            % mints exactly n_x - rank(F) null-space IDs on the non-empty
            % path, nothing on the empty branch (Sec. 7, approved reading).
            if ~isa(Ztgt, 'mms.rep.CZ')
                error('mms:dimension_mismatch', 'target must be a CZ.');
            end
            nx = obj.n;
            if ~(isnumeric(F) && isreal(F)) || size(F, 1) ~= Ztgt.n ...
                    || size(F, 2) ~= nx
                error('mms:dimension_mismatch', ...
                    'F must be %d x %d.', Ztgt.n, nx);
            end
            if ~isequal(size(f), [Ztgt.n 1])
                error('mms:dimension_mismatch', 'f must be %d x 1.', Ztgt.n);
            end
            if obj.emptyFlag || Ztgt.emptyFlag
                Zp = mms.rep.CZ.emptySet(nx);
                return;
            end

            ny = Ztgt.n;
            [U, ~, V] = svd(F);
            s = svd(F);                          % column of singular values
            tol = max(size(F)) * eps(max([s; 1]));
            r = sum(s > tol);

            % --- full row rank: exact generator-form stacking -------------
            % (Sec. 4 "Why constrained zonotopes?"): no co-range step is
            % needed and no SVD numerics enter the result - the preimage
            % stays parameterized by xi_s with the coupling
            % F G_s xi_s - G_t xi_t = c_t - f - F c_s.
            %
            % REFINED MINTING INVARIANT (approved 2026-08-05, refining the
            % Phase 1(a) literal "mints exactly n_x - rank(F)"):
            %   - THIS path (rank(F) = n_y, incl. wide maps n_y < n_x):
            %     mints 0. The constrained preimage Zs ∩ sigma^{-1}(Zt) is
            %     fully parameterized by (xi_s, xi_t) plus the coupling row;
            %     null-space IDs would be zero generator columns, and a zero
            %     column can never couple anything - dead generators would
            %     only inflate gamma in every downstream set.
            %   - the SVD co-range path below (rank(F) < n_y): mints exactly
            %     n_x - r null-space slab IDs, which there carry NONZERO
            %     columns.
            % Minting counts are per-path; both paths are exact.
            if r == ny
                [idsU, locs] = mms.internal.unionIds({obj.ids, Ztgt.ids});
                gU = numel(idsU);
                Gsp = zeros(nx, gU);        Gsp(:, locs{1}) = obj.G;
                FGp = zeros(ny, gU);        FGp(:, locs{1}) = F * obj.G;
                Gtp = zeros(ny, gU);        Gtp(:, locs{2}) = Ztgt.G;
                Asp = zeros(obj.nCon, gU);  Asp(:, locs{1}) = obj.A;
                Atp = zeros(Ztgt.nCon, gU); Atp(:, locs{2}) = Ztgt.A;
                A3 = [Asp; Atp; FGp - Gtp];
                b3 = [obj.b; Ztgt.b; Ztgt.c - f - F * obj.c];
                % v1.1 (Phase 6): dedup the assembled coupling (rows only)
                [A3, b3] = mms.internal.dedupConstraints(A3, b3, idsU);
                Zp = mms.rep.CZ(obj.c, Gsp, A3, b3, idsU);
                return;
            end

            U1 = U(:, 1:r); U2 = U(:, r+1:end);
            V1 = V(:, 1:r); V2 = V(:, r+1:end);
            sr = s(1:r);

            % --- step 1: co-range restriction of the target (App. H.2) ----
            Aaug = Ztgt.A;  baug = Ztgt.b;
            if r < ny
                Aaug = [Aaug; U2' * Ztgt.G];
                baug = [baug; U2' * (f - Ztgt.c)];
                % structural consistency of the affine system (no LP):
                % inconsistent equality rows => empty first-step intersection
                % => empty preimage, nothing minted (TESTPLAN Phase-1 note).
                if rank([Aaug, baug]) > rank(Aaug)
                    Zp = mms.rep.CZ.emptySet(nx);
                    return;
                end
            end

            % --- step 2: reduce to range coordinates ----------------------
            ctp = U1' * Ztgt.c;   Gtp = U1' * Ztgt.G;   fp = U1' * f;

            % --- step 3: standard preimage through the reduced full-row-
            % rank map, in generator form over x --------------------------
            Sinv = diag(1 ./ sr);                  % r x r, sound for r = 0
            cP = V1 * (Sinv * (ctp - fp));
            GP = V1 * (Sinv * Gtp);                % target ids carried
            idsP = Ztgt.ids;
            k = nx - r;                            % null-space directions
            if k > 0
                newIds = mms.id.mint(k);           % the ONLY preimage minting
                % Null-space slab bound — enclosure semantics (B3 rider):
                % rho_j = |V2_j'(c_s - c_P)| + sum_i |V2_j' G_s(:,i)| + 1.
                % The first two terms are the interval-arithmetic extent of
                % Zsrc along V2_j relative to c_P, an over-approximation by
                % the triangle inequality in EXACT arithmetic; the explicit
                % +1 margin dominates any floating-point rounding of those
                % terms (eps-scale), so the slab is a GUARANTEED enclosure
                % of the source's null-space extent and the subsequent
                % intersection with Zsrc cannot clip (exactness restored by
                % the exact coupling, never by the bound being tight).
                rho = abs(V2' * (obj.c - cP)) + sum(abs(V2' * obj.G), 2) + 1;
                GP = [GP, V2 .* rho'];
                idsP = [idsP, newIds];
            end
            AP = [Aaug, zeros(size(Aaug, 1), k)];
            P = mms.rep.CZ(cP, GP, AP, baug, idsP);

            Zp = intersect(obj, P);                % exact coupling, no minting
        end

        function Zi = project(obj, dims)
            % exact coordinate projection (Sec. 6.2); constraints survive.
            if ~(isnumeric(dims) && isvector(dims) ...
                    && all(mod(dims, 1) == 0) && all(dims >= 1) ...
                    && all(dims <= obj.n))
                error('mms:dimension_mismatch', ...
                    'dims must be indices in 1..%d.', obj.n);
            end
            mms.instr.bump('projection');   % category 2: projection / bookkeeping
            if obj.emptyFlag
                Zi = mms.rep.CZ.emptySet(numel(dims));
                return;
            end
            Zi = mms.rep.CZ(obj.c(dims), obj.G(dims, :), obj.A, obj.b, obj.ids);
        end
    end

    methods (Static)
        function E = emptySet(n)
            % distinguished syntactic empty set over R^n (API.md 2.1)
            E = mms.rep.CZ(zeros(n, 1), zeros(n, 0), zeros(0, 0), ...
                zeros(0, 1), zeros(1, 0, 'int64'), true);
        end
    end

    methods (Static, Hidden)
        function [A, b] = fixEmptyCon(A, b, gamma)
            % CORA may normalize empty constraint blocks to []; restore the
            % m x gamma / m x 1 shapes our contract pins.
            if isempty(A)
                A = zeros(0, gamma);
                b = zeros(0, 1);
            end
        end
    end
end
