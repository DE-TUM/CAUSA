classdef LZ
% LZ - logical zonotope <c,G> over B^n (spec paper Def. 4): the coset
% c (+) span_GF(2)(G), xi in {0,1}^gamma, with the generator-identity layer.
%
% Internally an LZ may carry a GF(2) constraint block <Ab, bb> (hidden):
% exact identity-aware intersection (App. F.1) stacks constraints instead of
% re-parameterizing the coset, which would destroy id sharing. The public
% constructor builds the unconstrained form of Def. 4.
%
% No CORA delegation: CORA v2025.2.0 has no logical-zonotope/GF(2) layer;
% this block is part of the paper's contribution (App. F.1).

    properties (SetAccess = immutable)
        c   logical  % n x 1
        G   logical  % n x gamma
        ids int64    % 1 x gamma
    end
    properties (SetAccess = immutable, Hidden)
        Ab logical   % m x gamma GF(2) constraints (internal)
        bb logical   % m x 1
        emptyFlag logical = false
    end
    properties (Dependent)
        n
        nGen
    end

    methods
        function obj = LZ(c, G, ids, Ab, bb, emptyFlag)
            narginchk(3, 6);
            if ~islogical(c) || (~isempty(c) && ~iscolumn(c))
                error('mms:dimension_mismatch', 'c must be a logical column.');
            end
            n = size(c, 1);
            if ~islogical(G) || size(G, 1) ~= n
                error('mms:dimension_mismatch', ...
                    'G must be logical with %d rows.', n);
            end
            gamma = size(G, 2);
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
            if nargin < 4, Ab = false(0, gamma); end
            if nargin < 5, bb = false(0, 1); end
            if ~islogical(Ab) || size(Ab, 2) ~= gamma
                error('mms:dimension_mismatch', 'Ab must be m x %d logical.', gamma);
            end
            if ~islogical(bb) || ~isequal(size(bb), [size(Ab, 1) 1])
                error('mms:dimension_mismatch', 'bb must be m x 1 logical.');
            end
            obj.c = c; obj.G = G; obj.ids = ids; obj.Ab = Ab; obj.bb = bb;
            if nargin == 6
                obj.emptyFlag = logical(emptyFlag);
            end
        end

        function v = get.n(obj),    v = size(obj.c, 1); end
        function v = get.nGen(obj), v = size(obj.G, 2); end

        function tf = isEmptyRep(obj)
            tf = obj.emptyFlag;
        end

        function Li = affineImage(obj, F, f)
            % App. F.1 — GF(2)-affine map x -> Fx (+) f, elementwise XOR.
            if ~islogical(F) || size(F, 2) ~= obj.n
                error('mms:dimension_mismatch', ...
                    'F must be logical with %d columns.', obj.n);
            end
            if ~islogical(f) || ~isequal(size(f), [size(F, 1) 1])
                error('mms:dimension_mismatch', 'f must be %d x 1 logical.', size(F, 1));
            end
            if obj.emptyFlag
                Li = mms.rep.LZ.emptySet(size(F, 1));
                return;
            end
            cNew = logical(mod(double(F) * double(obj.c) + double(f), 2));
            GNew = logical(mod(double(F) * double(obj.G), 2));
            Li = mms.rep.LZ(cNew, GNew, obj.ids, obj.Ab, obj.bb);
        end

        function L3 = intersect(obj, other)
            % App. F.1 — exact coset intersection: identity-aware alignment,
            % stacked GF(2) constraints, one XOR coupling block; emptiness
            % decided eagerly by exact GF(2) elimination. Never mints.
            mms.instr.bump('intersect');   % category 3: intersection
            if ~isa(other, 'mms.rep.LZ') || obj.n ~= other.n
                error('mms:dimension_mismatch', ...
                    'intersect requires two LZ over the same space.');
            end
            if obj.emptyFlag || other.emptyFlag
                L3 = mms.rep.LZ.emptySet(obj.n);
                return;
            end
            [idsU, locs] = mms.internal.unionIds({obj.ids, other.ids});
            gU = numel(idsU);
            G1p = false(obj.n, gU);   G1p(:, locs{1}) = obj.G;
            G2p = false(obj.n, gU);   G2p(:, locs{2}) = other.G;
            A1p = false(size(obj.Ab, 1), gU);   A1p(:, locs{1}) = obj.Ab;
            A2p = false(size(other.Ab, 1), gU); A2p(:, locs{2}) = other.Ab;
            coupling = xor(G1p, G2p);
            A3 = [A1p; A2p; coupling];
            b3 = [obj.bb; other.bb; xor(obj.c, other.c)];
            if ~mms.internal.gf2Feasible(A3, b3)
                L3 = mms.rep.LZ.emptySet(obj.n);
                return;
            end
            L3 = mms.rep.LZ(obj.c, G1p, idsU, A3, b3);
        end

        function Ls = stack(varargin)
            % GF(2) Cartesian product over the joint parameter space
            % (Def. 5), identity-aware: shared IDs share one column. Mirrors
            % CZ.stack; never mints.
            sets = varargin;
            ns = cellfun(@(L) L.n, sets);
            if any(cellfun(@(L) L.emptyFlag, sets))
                Ls = mms.rep.LZ.emptySet(sum(ns));
                return;
            end
            [idsU, locs] = mms.internal.unionIds( ...
                cellfun(@(L) L.ids, sets, 'UniformOutput', false));
            gU = numel(idsU);
            cAll = false(0, 1); GAll = false(0, gU);
            AAll = false(0, gU); bAll = false(0, 1);
            for i = 1:numel(sets)
                Li = sets{i};
                Gp = false(Li.n, gU);            Gp(:, locs{i}) = Li.G;
                Ap = false(size(Li.Ab, 1), gU);  Ap(:, locs{i}) = Li.Ab;
                cAll = [cAll; Li.c];             %#ok<AGROW>
                GAll = [GAll; Gp];               %#ok<AGROW>
                AAll = [AAll; Ap];               %#ok<AGROW>
                bAll = [bAll; Li.bb];            %#ok<AGROW>
            end
            Ls = mms.rep.LZ(cAll, GAll, idsU, AAll, bAll);
        end

        function Lp = preimage(obj, Fb, fb, Ltgt)
            % RETIRED FROM PROPAGATION (Gate 9.6): no UPR propagation path
            % calls this anymore - Boolean edges route through
            % mms.prop.boolCompatibility (joint + projection, no
            % preimage). Retained as a representation utility and as the
            % legacy reference for the Sec.-9 equivalence matrices
            % (BoolSweepTest), mirroring the CZ.preimage ruling.
            %
            % GF(2) constrained preimage Ls ∩ sigma^{-1}(Lt) (App. F.1):
            % generator-form stacking over the joint identity-aware
            % coefficient space, coupling rows
            %   Fb*G_s xi_s (+) G_t xi_t = Fb*c_s (+) fb (+) c_t,
            % eager exact elimination. The GF(2) block stays in the source
            % parameterization, so no null-space minting arises here (the
            % n_x - rank(F) rule of App. H.2 is a continuous-block concept).
            if ~isa(Ltgt, 'mms.rep.LZ')
                error('mms:dimension_mismatch', 'target must be an LZ.');
            end
            if ~islogical(Fb) || size(Fb, 1) ~= Ltgt.n || size(Fb, 2) ~= obj.n
                error('mms:dimension_mismatch', ...
                    'Fb must be %d x %d logical.', Ltgt.n, obj.n);
            end
            if ~islogical(fb) || ~isequal(size(fb), [Ltgt.n 1])
                error('mms:dimension_mismatch', 'fb must be %d x 1 logical.', Ltgt.n);
            end
            if obj.emptyFlag || Ltgt.emptyFlag
                Lp = mms.rep.LZ.emptySet(obj.n);
                return;
            end
            [idsU, locs] = mms.internal.unionIds({obj.ids, Ltgt.ids});
            gU = numel(idsU);
            FGs = logical(mod(double(Fb) * double(obj.G), 2));
            G1p = false(obj.n, gU);         G1p(:, locs{1}) = obj.G;
            Cp  = false(Ltgt.n, gU);        Cp(:, locs{1}) = FGs;
            Gtp = false(Ltgt.n, gU);        Gtp(:, locs{2}) = Ltgt.G;
            A1p = false(size(obj.Ab, 1), gU);   A1p(:, locs{1}) = obj.Ab;
            A2p = false(size(Ltgt.Ab, 1), gU);  A2p(:, locs{2}) = Ltgt.Ab;
            coupling = xor(Cp, Gtp);
            rhs = xor(xor(logical(mod(double(Fb) * double(obj.c), 2)), fb), Ltgt.c);
            A3 = [A1p; A2p; coupling];
            b3 = [obj.bb; Ltgt.bb; rhs];
            if ~mms.internal.gf2Feasible(A3, b3)
                Lp = mms.rep.LZ.emptySet(obj.n);
                return;
            end
            Lp = mms.rep.LZ(obj.c, G1p, idsU, A3, b3);
        end

        function Li = project(obj, dims)
            % PROJECT - coordinate projection (Sec. 9 / Gate 9.3): row
            % selection of c and G keeping ALL generator columns, ids, and
            % the hidden Ab/bb block - latent (zero-column) coefficients
            % remain existentially constrained, mirroring CZ.project.
            % Never mints. No field arithmetic involved (pure selection).
            mms.instr.bump('projection');   % category 2: projection / bookkeeping
            if ~(isnumeric(dims) && isrow(dims) && all(mod(dims, 1) == 0) ...
                    && all(dims >= 1) && all(dims <= obj.n))
                error('mms:dimension_mismatch', ...
                    'dims must be a row of indices in 1..%d.', obj.n);
            end
            if obj.emptyFlag
                Li = mms.rep.LZ.emptySet(numel(dims));
                return;
            end
            Li = mms.rep.LZ(obj.c(dims), obj.G(dims, :), obj.ids, ...
                obj.Ab, obj.bb);
        end

        function X = enumerate(obj)
            % API.md 2.6 — explicit element list for small cosets.
            if obj.emptyFlag
                X = false(obj.n, 0);
                return;
            end
            g = obj.nGen;
            if g > 20
                error('mms:too_large', ...
                    'enumerate supports at most 2^20 combinations (gamma = %d).', g);
            end
            if g == 0
                xis = zeros(1, 0);
            else
                xis = dec2bin(0:2^g - 1, g) - '0';       % (2^g) x g
            end
            keep = true(size(xis, 1), 1);
            if size(obj.Ab, 1) > 0
                lhs = mod(double(obj.Ab) * xis', 2);      % m x N
                keep = all(lhs == repmat(double(obj.bb), 1, size(xis, 1)), 1)';
            end
            xis = xis(keep, :);
            X = mod(double(obj.c) + double(obj.G) * xis', 2);   % n x K
            X = unique(X', 'rows')';
            X = logical(X);
        end
    end

    methods (Static)
        function E = emptySet(n)
            E = mms.rep.LZ(false(n, 1), false(n, 0), zeros(1, 0, 'int64'), ...
                false(0, 0), false(0, 1), true);
        end
    end
end
