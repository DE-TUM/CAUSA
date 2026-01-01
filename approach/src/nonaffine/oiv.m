classdef oiv
%OIV  Outward-rounded scalar interval (OD2b amendment B6).
%
%   v = oiv(x)        point interval [x, x]
%   v = oiv(lo, hi)   interval [lo, hi]
%
%   Arithmetic for the rigorous remainder bound of relations outside CORA's
%   Taylor-model function set (taylm_remainder). Every rounded operation's
%   result is widened by one ulp on each side (eps(x)): for an IEEE operation
%   rounded to nearest, the exact result lies within half an ulp of the
%   computed one, so the widened interval contains it. min, max, abs and
%   negation are exact and not widened. exp, log and sqrt are widened by two
%   ulps (library accuracy). Anything else raises oiv:unsupported -- the caller
%   then has no bound (NaN), never a guess.
    properties
        lo
        hi
    end
    methods
        function v = oiv(lo, hi)
            if nargin == 0, lo = 0; end
            if nargin < 2, hi = lo; end
            if isa(lo, 'oiv'), v = lo; return; end
            if ~isscalar(lo) || ~isscalar(hi) || ~(lo <= hi)
                error('oiv:bad', 'oiv needs scalars lo <= hi');
            end
            v.lo = double(lo); v.hi = double(hi);
        end
        function r = plus(a, b)
            a = oiv(a); b = oiv(b); r = oiv.out(a.lo + b.lo, a.hi + b.hi, 1);
        end
        function r = minus(a, b)
            a = oiv(a); b = oiv(b); r = oiv.out(a.lo - b.hi, a.hi - b.lo, 1);
        end
        function r = uminus(a), r = oiv(-a.hi, -a.lo); end
        function r = uplus(a), r = a; end
        function r = times(a, b)
            a = oiv(a); b = oiv(b);
            p = [a.lo * b.lo, a.lo * b.hi, a.hi * b.lo, a.hi * b.hi];
            r = oiv.out(min(p), max(p), 1);
        end
        function r = mtimes(a, b), r = times(a, b); end
        function r = rdivide(a, b)
            a = oiv(a); b = oiv(b);
            if b.lo <= 0 && b.hi >= 0
                error('oiv:divByZero', 'oiv: divisor interval contains 0');
            end
            inv = oiv.out(1 / b.hi, 1 / b.lo, 1);
            r = times(a, inv);
        end
        function r = mrdivide(a, b), r = rdivide(a, b); end
        function r = power(a, n)
            if isa(n, 'oiv')
                if n.lo ~= n.hi, error('oiv:unsupported', 'oiv: interval exponent'); end
                n = n.lo;
            end
            if n ~= round(n) || n < 0
                error('oiv:unsupported', 'oiv: only non-negative integer powers');
            end
            a = oiv(a);
            if n == 0, r = oiv(1); return; end
            if mod(n, 2) == 0, a = abs(a); end      % even power: work on |a| (exact)
            r = a;
            for k = 2:n, r = times(r, a); end
        end
        function r = mpower(a, n), r = power(a, n); end
        function r = max(a, b)
            if nargin < 2, r = a; return; end
            a = oiv(a); b = oiv(b); r = oiv(max(a.lo, b.lo), max(a.hi, b.hi));
        end
        function r = min(a, b)
            if nargin < 2, r = a; return; end
            a = oiv(a); b = oiv(b); r = oiv(min(a.lo, b.lo), min(a.hi, b.hi));
        end
        function r = abs(a)
            if a.lo >= 0, r = a;
            elseif a.hi <= 0, r = oiv(-a.hi, -a.lo);
            else, r = oiv(0, max(-a.lo, a.hi)); end
        end
        function r = sqrt(a)
            if a.lo < 0, error('oiv:unsupported', 'oiv: sqrt of a negative bound'); end
            r = oiv.out(sqrt(a.lo), sqrt(a.hi), 2);
        end
        function r = exp(a), r = oiv.out(exp(a.lo), exp(a.hi), 2); end
        function r = log(a)
            if a.lo <= 0, error('oiv:unsupported', 'oiv: log of a non-positive bound'); end
            r = oiv.out(log(a.lo), log(a.hi), 2);
        end
    end
    methods (Static)
        function r = out(lo, hi, k)
            % widen by k ulps on each side
            r = oiv(lo - k * eps(lo), hi + k * eps(hi));
        end
    end
end
