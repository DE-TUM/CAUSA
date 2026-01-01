classdef GFP < mms.field.Field
% GFP - prime field GF(p) (Gate 10.1): elements are canonical integers
% 0..p-1 stored as double arrays; arithmetic mod p. The constructor
% REFUSES composite (and non-)primes - Z/4, Z/6 have zero divisors and
% break Gaussian elimination (mms:field_not_prime).

    properties (SetAccess = immutable)
        p double
    end

    methods
        function obj = GFP(p)
            if ~(isnumeric(p) && isscalar(p) && p == floor(p) && p >= 2 ...
                    && isprime(p))
                error('mms:field_not_prime', ...
                    'GF(p) requires a prime p; got %s (zero divisors break elimination).', ...
                    num2str(p));
            end
            obj.p = double(p);
        end

        function c = add(obj, a, b)
            c = mod(a + b, obj.p);
        end

        function c = sub(obj, a, b)
            c = mod(a - b, obj.p);
        end

        function c = mul(obj, a, b)
            c = mod(a .* b, obj.p);
        end

        function c = inv(obj, a)
            if any(mod(a(:), obj.p) == 0)
                error('mms:field_zero_inverse', ...
                    'GF(%d): zero has no multiplicative inverse.', obj.p);
            end
            % Fermat: a^(p-2) mod p, elementwise via square-and-multiply
            c = ones(size(a));
            base = mod(a, obj.p);
            e = obj.p - 2;
            while e > 0
                if mod(e, 2) == 1
                    c = mod(c .* base, obj.p);
                end
                base = mod(base .* base, obj.p);
                e = floor(e / 2);
            end
        end

        function z = zero(~, m, n)
            z = zeros(m, n);
        end

        function o = one(~, m, n)
            o = ones(m, n);
        end

        function n = order(obj)
            n = obj.p;
        end

        function C = matmul(obj, A, B)
            % fast override; equals the generic fold (pinned in tests)
            C = mod(double(A) * double(B), obj.p);
        end
    end
end
