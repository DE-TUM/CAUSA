classdef niv
%NIV  The nearest-rounding twin of mmscore.state.niv (amendment A6, 2026-10-08): the
%   same interval operations in round-to-nearest, without oiv's one-ulp outward
%   widening, and literals as the nearest double. intervalRemainder evaluates the
%   min/max error term once with each class; the difference is the outward-rounding
%   padding, which A6 keeps unscaled (docs/amendments/A6.md). niv is NOT a rigorous
%   enclosure and is used for nothing else.
    properties
        lo
        hi
    end
    methods
        function o = niv(lo, hi)
            if nargin < 2, hi = lo; end
            if ~(lo <= hi), error('mmscore:state:niv', 'empty interval [%g, %g]', lo, hi); end
            o.lo = lo; o.hi = hi;
        end
        function r = plus(a, b)
            [a, b] = mmscore.state.niv.both(a, b);
            r = mmscore.state.niv(dn(a.lo + b.lo), up(a.hi + b.hi));
        end
        function r = minus(a, b)
            [a, b] = mmscore.state.niv.both(a, b);
            r = mmscore.state.niv(dn(a.lo - b.hi), up(a.hi - b.lo));
        end
        function r = uminus(a)
            r = mmscore.state.niv(-a.hi, -a.lo);
        end
        function r = uplus(a)
            r = a;
        end
        function r = times(a, b)
            [a, b] = mmscore.state.niv.both(a, b);
            p = [a.lo * b.lo, a.lo * b.hi, a.hi * b.lo, a.hi * b.hi];
            if any(isnan(p)), error('mmscore:state:niv', 'undefined product'); end
            r = mmscore.state.niv(dn(min(p)), up(max(p)));
        end
        function r = mtimes(a, b)
            r = times(a, b);
        end
        function r = rdivide(a, b)
            [a, b] = mmscore.state.niv.both(a, b);
            if b.lo <= 0 && b.hi >= 0
                error('mmscore:state:niv', 'division by an interval containing 0');
            end
            q = [a.lo / b.lo, a.lo / b.hi, a.hi / b.lo, a.hi / b.hi];
            r = mmscore.state.niv(dn(min(q)), up(max(q)));
        end
        function r = mrdivide(a, b)
            r = rdivide(a, b);
        end
        function r = power(a, n)
            if isa(n, 'mmscore.state.niv')
                if n.lo ~= n.hi, error('mmscore:state:niv', 'interval exponent'); end
                n = n.lo;
            end
            if n ~= round(n), error('mmscore:state:niv', 'non-integer power %g', n); end
            if n < 0, r = rdivide(mmscore.state.niv(1), power(a, -n)); return; end
            r = mmscore.state.niv(1);
            for k = 1:n, r = times(r, a); end
            if mod(n, 2) == 0 && r.lo < 0, r = mmscore.state.niv(0, r.hi); end   % x^even >= 0
        end
        function r = mpower(a, n)
            r = power(a, n);
        end
        function r = abs(a)
            if a.lo >= 0, r = a;
            elseif a.hi <= 0, r = mmscore.state.niv(-a.hi, -a.lo);
            else, r = mmscore.state.niv(0, max(-a.lo, a.hi));
            end
        end
        function r = min(a, b)
            [a, b] = mmscore.state.niv.both(a, b);
            r = mmscore.state.niv(min(a.lo, b.lo), min(a.hi, b.hi));
        end
        function r = max(a, b)
            [a, b] = mmscore.state.niv.both(a, b);
            r = mmscore.state.niv(max(a.lo, b.lo), max(a.hi, b.hi));
        end
        function r = sqrt(a)
            if a.lo < 0, error('mmscore:state:niv', 'sqrt of an interval reaching below 0'); end
            r = mmscore.state.niv(max(0, dn(dn(sqrt(a.lo)))), up(up(sqrt(a.hi))));
        end
    end
    methods (Static)
        function o = lit(s)
            d = str2double(s);
            nd = numel(regexprep(s, '[^0-9]', ''));
            if isempty(regexp(s, '[.eE]', 'once')) && nd <= 15
                o = mmscore.state.niv(d);                      % an integer double holds exactly
            else
                o = mmscore.state.niv(dn(dn(d)), up(up(d)));
            end
        end
        function [a, b] = both(a, b)
            if ~isa(a, 'mmscore.state.niv'), a = mmscore.state.niv(a); end
            if ~isa(b, 'mmscore.state.niv'), b = mmscore.state.niv(b); end
        end
    end
end

function y = dn(x)
    y = x;
end

function y = up(x)
    y = x;
end
