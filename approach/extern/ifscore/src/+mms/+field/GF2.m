classdef GF2 < mms.field.Field
% GF2 - the two-element field {0,1} on logical arrays: add = xor,
% sub = xor (characteristic 2), mul = and, inv(1) = 1. The ONLY place in
% the library where GF(2) arithmetic is spelled out (non-negotiable 7);
% everything discrete-relational goes through this class.

    methods
        function c = add(~, a, b)
            c = xor(a, b);
        end

        function c = sub(~, a, b)
            c = xor(a, b);          % -1 = 1 in characteristic 2
        end

        function c = mul(~, a, b)
            c = a & b;
        end

        function c = inv(~, a)
            if any(~a(:))
                error('mms:field_zero_inverse', ...
                    'GF(2): zero has no multiplicative inverse.');
            end
            c = a;                  % inv(1) = 1
        end

        function z = zero(~, m, n)
            z = false(m, n);
        end

        function o = one(~, m, n)
            o = true(m, n);
        end

        function n = order(~)
            n = 2;
        end

        function E = eye(~, n)
            E = logical(eye(n));
        end

        function C = matmul(~, A, B)
            % fast override; semantically identical to Field.matmul
            % (pinned by FieldGF2Test/matmulMatchesReference)
            C = logical(mod(double(A) * double(B), 2));
        end
    end
end
