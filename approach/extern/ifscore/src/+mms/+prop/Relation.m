classdef Relation
% RELATION - an n-ary affine consistency relation over k >= 2 endpoints
% (N_ARY_DESIGN.md, ruling 2026-08-19; generalizes the binary form and
% retires the functional AffineMap):
%
%     R_e = { (x_1, ..., x_k) | sum_i H_i x_i = h }.
%
% The relation is NOT directional: any source->target labelling denotes
% only the propagation schedule, never an orientation of R_e. Refinement of
% any endpoint projects the joint feasible region onto that endpoint (the
% compatibility operator); no inverse is ever formed.
%
% Special cases (both exactly expressible, semantically identical):
%   binary relation      k = 2:  H_s x_s + H_t x_t = h  (the paper's Def. 7
%                        binary core; Hs/Ht views provided for k == 2)
%   functional transfer  x_t = F x_s + f:
%                        fromAffine(F, f)      -> {-F, I}, h = f
%   wide fan-in          y = F (x_1;...;x_m) + f:
%                        fromWideAffine(F,f,d) -> {-F_1,...,-F_m, I}, h = f
%                        (F_i = the columns of F for source i; the target
%                        identity block is LAST)
%
% Continuous (real) relations only here; the Boolean/GF(2) analogue
% ((+)_i H_i x_i = h) is the BoolRelation block (spec Sec. 9 / App. F.1).

    properties (SetAccess = immutable)
        H   cell     % 1 x k cell of m x n_i blocks
        h   double   % m x 1
        aligned logical = false  % identity-aware application semantics
        % (design rule 3): true for relations LOWERED from the retired
        % functional path (fromAffine / fromWideAffine / fromMap /
        % fromLogical) - they apply in 'aligned' compatibility mode exactly
        % as the AffineMap path did; raw relations keep the set-level
        % 'product' semantics of the relational theory (Gate 4).
    end
    properties (Dependent)
        k    % arity (number of endpoints)
        m    % number of relation rows
        dims % 1 x k per-endpoint state dimensions
        Hs   % binary view: H{1} (k == 2 only)
        Ht   % binary view: H{2} (k == 2 only)
        ns   % binary view: size(H{1}, 2) (k == 2 only)
        nt   % binary view: size(H{2}, 2) (k == 2 only)
    end

    methods
        function obj = Relation(A, B, C, D)
            % Relation({H_1, ..., H_k}, h [, aligned])   n-ary form (k >= 2)
            % Relation(Hs, Ht, h [, aligned])            binary form (back-compat)
            narginchk(2, 4);
            al = false;
            if ~iscell(A)
                narginchk(3, 4);
                blocks = {A, B}; h = C;      % binary constructor
                if nargin == 4, al = logical(D); end
            else
                blocks = A;     h = B;       % n-ary constructor
                if nargin >= 3 && ~isempty(C), al = logical(C); end
            end
            if numel(blocks) < 2
                error('mms:dimension_mismatch', ...
                    'a relation couples at least 2 endpoints (got %d).', numel(blocks));
            end
            m = size(blocks{1}, 1);
            for i = 1:numel(blocks)
                Hi = blocks{i};
                if ~(isnumeric(Hi) && isreal(Hi) && ismatrix(Hi))
                    error('mms:dimension_mismatch', ...
                        'endpoint block %d must be a real matrix.', i);
                end
                if size(Hi, 1) ~= m
                    error('mms:dimension_mismatch', ...
                        'endpoint blocks must share the row count (block %d: %d vs %d).', ...
                        i, size(Hi, 1), m);
                end
                blocks{i} = double(Hi);
            end
            if ~(isnumeric(h) && isreal(h) && isequal(size(h), [m 1]))
                error('mms:dimension_mismatch', 'h must be %d x 1.', m);
            end
            obj.H = reshape(blocks, 1, []);
            obj.h = double(h);
            obj.aligned = al;
        end

        function v = get.k(obj),    v = numel(obj.H); end
        function v = get.m(obj),    v = size(obj.H{1}, 1); end
        function v = get.dims(obj), v = cellfun(@(Hi) size(Hi, 2), obj.H); end

        function v = get.Hs(obj)
            obj.assertBinary('Hs');
            v = obj.H{1};
        end
        function v = get.Ht(obj)
            obj.assertBinary('Ht');
            v = obj.H{2};
        end
        function v = get.ns(obj)
            obj.assertBinary('ns');
            v = size(obj.H{1}, 2);
        end
        function v = get.nt(obj)
            obj.assertBinary('nt');
            v = size(obj.H{2}, 2);
        end

        function tf = satisfies(obj, varargin)
            % membership of a concrete tuple in R_e (exact up to tol).
            %   satisfies({x_1, ..., x_k} [, tol])   n-ary form
            %   satisfies(xs, xt [, tol])            binary form (back-compat)
            if ~isempty(varargin) && iscell(varargin{1})
                xs = varargin{1};
                tol = 1e-9; if numel(varargin) > 1, tol = varargin{2}; end
            else
                obj.assertBinary('satisfies(xs, xt)');
                if numel(varargin) < 2
                    error('mms:dimension_mismatch', ...
                        'binary satisfies takes (xs, xt [, tol]).');
                end
                xs = varargin(1:2);
                tol = 1e-9; if numel(varargin) > 2, tol = varargin{3}; end
            end
            if numel(xs) ~= obj.k
                error('mms:dimension_mismatch', ...
                    'tuple has %d components; relation has %d endpoints.', ...
                    numel(xs), obj.k);
            end
            d = obj.dims;
            acc = -obj.h;
            for i = 1:obj.k
                xi = xs{i}; xi = xi(:);
                if numel(xi) ~= d(i)
                    error('mms:dimension_mismatch', ...
                        'component %d has %d entries; endpoint dim is %d.', ...
                        i, numel(xi), d(i));
                end
                acc = acc + obj.H{i} * xi;
            end
            tf = norm(acc, inf) <= tol * max(1, norm(obj.h, inf));
        end

        function [Hs, Ht, hh] = stackedBinary(obj)
            % the k-ary relation viewed as the binary relation on the
            % stacked source product space (sources first, target LAST):
            % Hs = [H_1 ... H_{k-1}], Ht = H_k. For k = 2 this is the
            % identity view. This is how the refinement core consumes
            % hyperedges: ONE stacked joint, all endpoints projected.
            Hs = horzcat(obj.H{1:end-1});
            Ht = obj.H{end};
            hh = obj.h;
        end

        function P = permute(obj, perm)
            % the SAME relation with endpoints relabelled by perm (a
            % permutation of 1:k). NOT an inverse - identical solution set.
            if ~(isnumeric(perm) && isequal(sort(perm(:)'), 1:obj.k))
                error('mms:dimension_mismatch', ...
                    'perm must be a permutation of 1:%d.', obj.k);
            end
            P = mms.prop.Relation(obj.H(perm), obj.h, obj.aligned);
        end

        function rev = reverse(obj)
            % binary endpoint swap (s <-> t); k > 2 must use permute.
            obj.assertBinary('reverse');
            rev = obj.permute([2 1]);
        end
    end

    methods (Access = private)
        function assertBinary(obj, what)
            if obj.k ~= 2
                error('mms:dimension_mismatch', ...
                    '%s is binary-only (k = %d); use H{i}/dims/permute.', ...
                    what, obj.k);
            end
        end
    end

    methods (Static)
        function r = fromAffine(F, f)
            % functional transfer x_t = F x_s + f  ==>  binary relation
            % H_s = -F, H_t = I_{nt}, h = f  (nt = size(F,1)).
            if ~(isnumeric(F) && isreal(F) && ismatrix(F))
                error('mms:dimension_mismatch', 'F must be a real matrix.');
            end
            nt = size(F, 1);
            if ~(isnumeric(f) && isreal(f) && isequal(size(f), [nt 1]))
                error('mms:dimension_mismatch', 'f must be %d x 1.', nt);
            end
            r = mms.prop.Relation(-double(F), eye(nt), double(f), true);
        end

        function r = fromWideAffine(F, f, srcDims)
            % wide fan-in y = F (x_1; ...; x_m) + f  ==>  (m+1)-ary relation
            % {-F_1, ..., -F_m, I}, h = f, where F_i is the column block of F
            % for source i (srcDims partitions the columns) and the target
            % identity block is LAST. Retires the wide AffineMap.
            if ~(isnumeric(F) && isreal(F) && ismatrix(F))
                error('mms:dimension_mismatch', 'F must be a real matrix.');
            end
            srcDims = srcDims(:)';
            if ~(isnumeric(srcDims) && all(srcDims >= 1) ...
                    && all(mod(srcDims, 1) == 0))
                error('mms:dimension_mismatch', ...
                    'srcDims must be positive integer dimensions.');
            end
            if sum(srcDims) ~= size(F, 2)
                error('mms:dimension_mismatch', ...
                    'srcDims must partition the columns of F (%d vs %d).', ...
                    sum(srcDims), size(F, 2));
            end
            nt = size(F, 1);
            if ~(isnumeric(f) && isreal(f) && isequal(size(f), [nt 1]))
                error('mms:dimension_mismatch', 'f must be %d x 1.', nt);
            end
            blocks = cell(1, numel(srcDims) + 1);
            off = 0;
            for i = 1:numel(srcDims)
                blocks{i} = -double(F(:, off + (1:srcDims(i))));
                off = off + srcDims(i);
            end
            blocks{end} = eye(nt);
            r = mms.prop.Relation(blocks, double(f), true);
        end
    end
end
