classdef GFPK < mms.field.Field
% GFPK - extension field GF(p^k) (Gate 10.2) via polynomial arithmetic
% modulo a monic irreducible polynomial, with log/antilog tables built
% from a primitive element. Elements are canonical integer codes
% e = sum_i c_i p^i, where c_i (0..p-1) is the coefficient of x^i.
%
% irreducible: ascending coefficients, length k+1, monic (top coeff 1).
%   GF(4)  = GFPK(2,2,[1 1 1])   -> x^2 + x + 1
%   GF(8)  = GFPK(2,3,[1 1 0 1]) -> x^3 + x + 1
%   GF(9)  = GFPK(3,2,[1 0 1])   -> x^2 + 1
%
% Table self-validation IS the irreducibility test: the constructor
% requires a primitive element whose powers enumerate all q-1 nonzero
% elements; a reducible polynomial has zero divisors and admits no such
% element, raising mms:field_reducible.

    properties (SetAccess = immutable)
        p double
        k double
        irr double     % ascending, length k+1, monic
        q double       % p^k
        gen double     % a primitive element (code)
        antilog double % 1 x (q-1): antilog(i+1) = gen^i
        logtab double  % 1 x q: logtab(e+1) = discrete log of e (NaN for 0)
    end

    methods
        function obj = GFPK(p, k, irr)
            if ~(isscalar(p) && p >= 2 && p == floor(p) && isprime(p))
                error('mms:field_not_prime', 'GF(p^k) needs prime p; got %s.', num2str(p));
            end
            if ~(isscalar(k) && k >= 1 && k == floor(k))
                error('mms:dimension_mismatch', 'k must be a positive integer.');
            end
            if ~(isvector(irr) && numel(irr) == k+1 && irr(end) == 1 ...
                    && all(irr == floor(irr)) && all(irr >= 0) && all(irr < p))
                error('mms:dimension_mismatch', ...
                    'irr must be a monic length-%d coefficient row over GF(%d).', k+1, p);
            end
            obj.p = double(p); obj.k = double(k); obj.irr = double(irr(:)');
            obj.q = p^k;

            % find a primitive element: its powers must enumerate all q-1
            % nonzero elements (this simultaneously certifies irreducibility)
            found = 0;
            for cand = 2:obj.q-1
                [ok, al] = obj.tryGenerator(cand);
                if ok, found = cand; obj.antilog = al; break; end
            end
            if found == 0
                error('mms:field_reducible', ...
                    ['no primitive element for the given polynomial over ' ...
                     'GF(%d^%d): it is reducible (zero divisors).'], p, k);
            end
            obj.gen = found;
            lt = nan(1, obj.q);
            for i = 0:obj.q-2
                lt(obj.antilog(i+1) + 1) = i;
            end
            obj.logtab = lt;
        end

        function c = add(obj, a, b)
            c = arrayfun(@(x, y) obj.addS(x, y), a, b);
        end
        function c = sub(obj, a, b)
            c = arrayfun(@(x, y) obj.subS(x, y), a, b);
        end
        function c = mul(obj, a, b)
            c = arrayfun(@(x, y) obj.mulS(x, y), a, b);
        end
        function c = inv(obj, a)
            if any(a(:) == 0)
                error('mms:field_zero_inverse', ...
                    'GF(%d): zero has no multiplicative inverse.', obj.q);
            end
            c = arrayfun(@(x) obj.antilog(mod(-obj.logtab(x+1), obj.q-1) + 1), a);
        end
        function z = zero(~, m, n), z = zeros(m, n); end
        function o = one(~, m, n),  o = ones(m, n);  end
        function n = order(obj),    n = obj.q;        end
        function g = generator(obj), g = obj.gen;     end
    end

    methods (Access = private)
        function d = digits(obj, e)
            d = zeros(1, obj.k); t = e;
            for i = 1:obj.k
                d(i) = mod(t, obj.p); t = floor(t / obj.p);
            end
        end
        function e = encode(obj, d)
            e = 0;
            for i = 1:obj.k
                e = e + mod(d(i), obj.p) * obj.p^(i-1);
            end
        end
        function c = addS(obj, a, b)
            c = obj.encode(mod(obj.digits(a) + obj.digits(b), obj.p));
        end
        function c = subS(obj, a, b)
            c = obj.encode(mod(obj.digits(a) - obj.digits(b), obj.p));
        end
        function c = mulS(obj, a, b)
            da = obj.digits(a); db = obj.digits(b);
            prod = zeros(1, 2*obj.k - 1);          % polynomial product (ascending)
            for i = 1:obj.k
                for j = 1:obj.k
                    prod(i+j-1) = mod(prod(i+j-1) + da(i)*db(j), obj.p);
                end
            end
            c = obj.encode(obj.polymod(prod));
        end
        function r = polymod(obj, poly)
            % reduce an ascending-coefficient polynomial mod irr over GF(p)
            poly = mod(poly, obj.p);
            for deg = numel(poly)-1 : -1 : obj.k       % degree index = pos-1
                c = poly(deg+1);
                if c ~= 0
                    shift = deg - obj.k;               % subtract c*x^shift*irr
                    for i = 1:obj.k+1
                        poly(shift+i) = mod(poly(shift+i) - c*obj.irr(i), obj.p);
                    end
                end
            end
            r = poly(1:obj.k);
        end
        function [ok, al] = tryGenerator(obj, g)
            % powers of g; primitive iff they hit all q-1 nonzero elements
            al = zeros(1, obj.q-1);
            x = 1;
            for i = 0:obj.q-2
                al(i+1) = x;
                x = obj.mulS(x, g);
                if x == 0, ok = false; return; end     % zero divisor
            end
            ok = (x == 1) && (numel(unique(al)) == obj.q-1) && all(al >= 1);
        end
    end
end
