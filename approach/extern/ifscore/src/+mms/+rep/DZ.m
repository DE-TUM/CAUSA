classdef DZ
% DZ - discrete zonotope over a finite field F (Gate 10.3): the
% field-generic generalization of mms.rep.LZ (which remains the pinned
% GF(2)/logical special case). Represents the coset
%   { c + G xi : xi in F^gamma, A xi = b }
% with element codes 0..q-1 (double), the generator-identity layer, and a
% hidden field constraint block <A,b>. Emptiness is decided by
% mms.internal.fieldFeasible. Never mints.

    properties (SetAccess = immutable)
        c   double   % n x 1 element codes
        G   double   % n x gamma
        ids int64    % 1 x gamma
        field        % mms.field.Field handle
    end
    properties (SetAccess = immutable, Hidden)
        A double     % m x gamma field constraints
        b double     % m x 1
        emptyFlag logical = false
    end
    properties (Dependent)
        n
        nGen
    end

    methods
        function obj = DZ(c, G, ids, field, A, b, emptyFlag)
            narginchk(4, 7);
            if ~isa(field, 'mms.field.Field')
                error('mms:dimension_mismatch', 'field must be a mms.field.Field.');
            end
            q = field.order();
            if ~(isnumeric(c) && (isempty(c) || iscolumn(c)))
                error('mms:dimension_mismatch', 'c must be a numeric column.');
            end
            n = size(c, 1);
            if ~(isnumeric(G) && size(G, 1) == n)
                error('mms:dimension_mismatch', 'G must have %d rows.', n);
            end
            gamma = size(G, 2);
            if ~(isnumeric(ids) && isequal(size(ids), [1 gamma]))
                error('mms:invalid_ids', 'ids must be a 1 x %d row.', gamma);
            end
            ids = int64(ids);
            if gamma > 0 && (any(ids <= 0) || numel(unique(ids)) ~= gamma)
                error('mms:invalid_ids', 'ids must be positive and unique.');
            end
            if nargin < 5, A = zeros(0, gamma); end
            if nargin < 6, b = zeros(0, 1); end
            if size(A, 2) ~= gamma
                error('mms:dimension_mismatch', 'A must have %d columns.', gamma);
            end
            if ~isequal(size(b), [size(A, 1) 1])
                error('mms:dimension_mismatch', 'b must be %d x 1.', size(A, 1));
            end
            mms.rep.DZ.checkCodes(c, q); mms.rep.DZ.checkCodes(G, q);
            mms.rep.DZ.checkCodes(A, q); mms.rep.DZ.checkCodes(b, q);
            obj.c = double(c); obj.G = double(G); obj.ids = ids;
            obj.field = field; obj.A = double(A); obj.b = double(b);
            if nargin == 7, obj.emptyFlag = logical(emptyFlag); end
        end

        function v = get.n(obj),    v = size(obj.c, 1); end
        function v = get.nGen(obj), v = size(obj.G, 2); end

        function tf = isEmptyRep(obj), tf = obj.emptyFlag; end

        function Ls = stack(varargin)
            % identity-aware GF-Cartesian product; shared ids share one
            % column; all operands must be over the same field. Never mints.
            sets = varargin;
            F = sets{1}.field;
            for i = 2:numel(sets)
                if sets{i}.field.order() ~= F.order()
                    error('mms:field_mismatch', 'DZ.stack needs one field.');
                end
            end
            ns = cellfun(@(L) L.n, sets);
            if any(cellfun(@(L) L.emptyFlag, sets))
                Ls = mms.rep.DZ.emptySet(sum(ns), F);
                return;
            end
            [idsU, locs] = mms.internal.unionIds( ...
                cellfun(@(L) L.ids, sets, 'UniformOutput', false));
            gU = numel(idsU);
            cAll = zeros(0, 1); GAll = zeros(0, gU);
            AAll = zeros(0, gU); bAll = zeros(0, 1);
            for i = 1:numel(sets)
                Li = sets{i};
                Gp = zeros(Li.n, gU);           Gp(:, locs{i}) = Li.G;
                Ap = zeros(size(Li.A, 1), gU);  Ap(:, locs{i}) = Li.A;
                cAll = [cAll; Li.c];  GAll = [GAll; Gp]; %#ok<AGROW>
                AAll = [AAll; Ap];    bAll = [bAll; Li.b]; %#ok<AGROW>
            end
            Ls = mms.rep.DZ(cAll, GAll, idsU, F, AAll, bAll);
        end

        function Li = project(obj, dims)
            % row selection keeping ALL generator columns, ids, constraints
            % (latent constrained coefficients survive); never mints
            mms.instr.bump('projection');   % category 2: projection / bookkeeping
            if ~(isnumeric(dims) && isrow(dims) && all(dims >= 1) ...
                    && all(dims <= obj.n))
                error('mms:dimension_mismatch', 'dims out of range.');
            end
            if obj.emptyFlag
                Li = mms.rep.DZ.emptySet(numel(dims), obj.field);
                return;
            end
            Li = mms.rep.DZ(obj.c(dims), obj.G(dims, :), obj.ids, ...
                obj.field, obj.A, obj.b);
        end

        function X = enumerate(obj)
            % explicit element list (gamma small); A xi = b filtered
            if obj.emptyFlag, X = zeros(obj.n, 0); return; end
            F = obj.field; q = F.order(); g = obj.nGen;
            if g > 16
                error('mms:too_large', 'enumerate supports q^gamma <= q^16.');
            end
            if g == 0
                xis = zeros(0, 1);
                combos = 1;
            else
                combos = q^g;
                xis = zeros(g, combos);
                for j = 1:g
                    period = q^(j-1);
                    col = mod(floor((0:combos-1) / period), q);
                    xis(j, :) = col;
                end
            end
            keep = true(1, combos);
            if size(obj.A, 1) > 0
                for cIdx = 1:combos
                    lhs = F.matmul(obj.A, xis(:, cIdx));
                    keep(cIdx) = isequal(double(lhs), obj.b);
                end
            end
            xis = xis(:, keep);
            if isempty(xis)
                X = repmat(obj.c, 1, size(xis, 2));
            else
                X = zeros(obj.n, size(xis, 2));
                for cIdx = 1:size(xis, 2)
                    X(:, cIdx) = double(F.add(obj.c, F.matmul(obj.G, xis(:, cIdx))));
                end
            end
            X = unique(X', 'rows')';
        end
    end

    methods (Static)
        function E = emptySet(n, field)
            E = mms.rep.DZ(zeros(n, 1), zeros(n, 0), zeros(1, 0, 'int64'), ...
                field, zeros(0, 0), zeros(0, 1), true);
        end
        function checkCodes(A, q)
            v = double(A(:));
            if ~isempty(v) && (any(v ~= floor(v)) || any(v < 0) || any(v >= q))
                error('mms:field_element', ...
                    'entries must be canonical codes 0..%d.', q - 1);
            end
        end
    end
end
