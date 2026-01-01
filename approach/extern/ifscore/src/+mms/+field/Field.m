classdef (Abstract) Field
% FIELD - abstract finite-field interface (Sec. 9, non-negotiable 7): all
% relational algebraic machinery over discrete domains (relation type,
% joint construction, elimination, projections) is written against this
% interface, never against inline modular arithmetic. GF(2)
% (mms.field.GF2) is the sole implementation in Sec. 9; a later GF(p^k)
% extension is one subclass plus a parametrized rerun, no structural
% change.
%
% Elementwise vectorized: add/sub/mul accept equal-sized arrays (or a
% scalar and an array, per MATLAB broadcasting of the underlying ops).
% inv is elementwise on units and must error with mms:field_zero_inverse
% on any zero. zero/one build constant arrays; eye and matmul are derived
% here from the abstract ops (subclasses may override for speed).

    methods (Abstract)
        c = add(obj, a, b)     % elementwise a + b
        c = sub(obj, a, b)     % elementwise a - b
        c = mul(obj, a, b)     % elementwise a * b
        c = inv(obj, a)        % elementwise multiplicative inverse (units only)
        z = zero(obj, m, n)    % m x n additive identity
        o = one(obj, m, n)     % m x n multiplicative identity
        n = order(obj)         % field size q (Gate 10.1)
    end

    methods
        function E = eye(obj, n)
            % n x n identity matrix, derived from zero/one
            E = obj.zero(n, n);
            o = obj.one(1, 1);
            for i = 1:n
                E(i, i) = o;
            end
        end

        function C = matmul(obj, A, B)
            % generic matrix product from the elementwise ops (fold over k);
            % exact by construction
            [m, k] = size(A);
            [k2, n] = size(B);
            if k ~= k2
                error('mms:dimension_mismatch', ...
                    'matmul: inner dimensions %d and %d differ.', k, k2);
            end
            C = obj.zero(m, n);
            for kk = 1:k
                C = obj.add(C, obj.mul(repmat(A(:, kk), 1, n), ...
                                       repmat(B(kk, :), m, 1)));
            end
        end
    end
end
