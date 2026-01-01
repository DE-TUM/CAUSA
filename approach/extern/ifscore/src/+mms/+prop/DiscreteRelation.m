classdef DiscreteRelation
% DISCRETERELATION - an n-ary consistency relation between discrete models
% over a finite field (Gate 10.1 binary; Gate R3 n-ary, N_ARY_DESIGN.md):
%
%     R_e = { (x_1,...,x_k) in F^{n_1} x ... x F^{n_k} | sum_i H_i x_i = h },
%
% k >= 2. The binary form (Hs, Ht, h, field) is the k = 2 special case and
% keeps its exact legacy surface (Hs/Ht/ns/nt views, satisfies(xs, xt),
% reverse). BoolRelation remains the thin deprecated GF(2) alias.
%
% Arithmetic goes exclusively through the carried mms.field.Field handle.
% Storage is as-given (logical arrays for GF(2), canonical-integer double
% arrays 0..q-1 otherwise); entries are validated against the field order.
% Membership is EXACT - no tolerance over a finite field. The relation is
% not directional; reverse() relabels endpoints of the identical set.
%
% SIGNED CONVENTION (pinned by DiscreteRelationTest): fromMap(F, f, field)
% mirrors the continuous Relation.fromAffine -
%     Hs = -F (field negation), Ht = I, h = f.
% Over GF(2), -F = F, which is the ONLY reason Sec. 9's fromLogical
% shortcut (Hs = Fb) was correct; over p > 2 the shortcut yields a
% provably wrong solution set (charTwoShortcutProvablyWrongOverGF3).

    properties (SetAccess = immutable)
        H   cell     % 1 x k cell of m x n_i endpoint blocks
        h
        field    % mms.field.Field handle
        aligned logical = false  % identity-aware application semantics
        % (mirrors Relation.aligned): true for fromMap / fromLogical
        % lowerings of the retired functional path.
    end
    properties (Dependent)
        k    % arity
        m    % relation rows
        dims % 1 x k per-endpoint dimensions
        Hs   % binary view: H{1} (k == 2 only)
        Ht   % binary view: H{2} (k == 2 only)
        ns   % binary view (k == 2 only)
        nt   % binary view (k == 2 only)
    end

    methods
        function obj = DiscreteRelation(A, B, C, D, E)
            % DiscreteRelation(Hs, Ht, h, field [, aligned])      binary form
            % DiscreteRelation({H_1..H_k}, h, field [, aligned])  n-ary form
            narginchk(3, 5);
            al = false;
            if ~iscell(A)
                narginchk(4, 5);
                blocks = {A, B}; h = C; field = D;
                if nargin == 5, al = logical(E); end
            else
                blocks = A; h = B; field = C;
                if nargin >= 4 && ~isempty(D), al = logical(D); end
            end
            if ~isa(field, 'mms.field.Field')
                error('mms:dimension_mismatch', 'field must be a mms.field.Field.');
            end
            if numel(blocks) < 2
                error('mms:dimension_mismatch', ...
                    'a relation couples at least 2 endpoints (got %d).', numel(blocks));
            end
            m = size(blocks{1}, 1);
            for i = 1:numel(blocks)
                mms.prop.DiscreteRelation.checkElements(blocks{i}, field, ...
                    sprintf('H{%d}', i));
                if size(blocks{i}, 1) ~= m
                    error('mms:dimension_mismatch', ...
                        'endpoint blocks must share the row count (block %d: %d vs %d).', ...
                        i, size(blocks{i}, 1), m);
                end
            end
            if ~isequal(size(h), [m 1])
                error('mms:dimension_mismatch', 'h must be %d x 1.', m);
            end
            mms.prop.DiscreteRelation.checkElements(h, field, 'h');
            obj.H = reshape(blocks, 1, []);
            obj.h = h; obj.field = field;
            obj.aligned = al;
        end

        function v = get.k(obj),    v = numel(obj.H); end
        function v = get.m(obj),    v = size(obj.H{1}, 1); end
        function v = get.dims(obj), v = cellfun(@(Hi) size(Hi, 2), obj.H); end

        function v = get.Hs(obj), obj.assertBinary('Hs'); v = obj.H{1}; end
        function v = get.Ht(obj), obj.assertBinary('Ht'); v = obj.H{2}; end
        function v = get.ns(obj), obj.assertBinary('ns'); v = size(obj.H{1}, 2); end
        function v = get.nt(obj), obj.assertBinary('nt'); v = size(obj.H{2}, 2); end

        function [Hs, Ht, hh] = stackedBinary(obj)
            % the k-ary relation viewed as the binary relation on the
            % stacked source product space (sources first, target LAST).
            % Concatenation is storage-preserving: logical blocks stay
            % logical (GF(2)), canonical-integer blocks stay double.
            Hs = horzcat(obj.H{1:end-1});
            Ht = obj.H{end};
            hh = obj.h;
        end

        function tf = satisfies(obj, xs, xt)
            % exact membership of a concrete pair in the BINARY relation
            obj.assertBinary('satisfies(xs, xt)');
            xs = xs(:); xt = xt(:);
            if numel(xs) ~= obj.ns || numel(xt) ~= obj.nt
                error('mms:dimension_mismatch', ...
                    'xs/xt must have lengths %d/%d.', obj.ns, obj.nt);
            end
            F = obj.field;
            lhs = F.add(F.matmul(obj.Hs, xs), F.matmul(obj.Ht, xt));
            tf = isequal(double(lhs), double(obj.h));
        end

        function rev = reverse(obj)
            % identical solution set with endpoint roles swapped - NOT an
            % inverse. Binary-only; higher arities relabel via block order.
            obj.assertBinary('reverse');
            rev = mms.prop.DiscreteRelation(obj.Ht, obj.Hs, obj.h, obj.field);
        end
    end

    methods (Access = private)
        function assertBinary(obj, what)
            if obj.k ~= 2
                error('mms:dimension_mismatch', ...
                    '%s is binary-only (k = %d); use H{i}/dims/stackedBinary.', ...
                    what, obj.k);
            end
        end
    end

    methods (Static)
        function r = fromMap(F, f, field)
            % functional transfer x_t = F x_s + f over the field:
            % Hs = -F (field negation), Ht = I, h = f
            mms.prop.DiscreteRelation.checkElements(F, field, 'F');
            nt = size(F, 1);
            if ~isequal(size(f), [nt 1])
                error('mms:dimension_mismatch', 'f must be %d x 1.', nt);
            end
            mms.prop.DiscreteRelation.checkElements(f, field, 'f');
            Hs = field.sub(field.zero(size(F, 1), size(F, 2)), F);
            r = mms.prop.DiscreteRelation(Hs, field.eye(nt), f, field, true);
        end

        function checkElements(A, field, name)
            % storage-agnostic element validation against the field order
            if ~((isnumeric(A) || islogical(A)) && ismatrix(A))
                error('mms:dimension_mismatch', '%s must be a matrix.', name);
            end
            v = double(A(:));
            if any(v ~= floor(v)) || any(v < 0) || any(v >= field.order())
                error('mms:field_element', ...
                    '%s entries must be canonical elements 0..%d.', ...
                    name, field.order() - 1);
            end
        end
    end
end
