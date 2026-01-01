classdef oiv
%OIV  An outward-rounded interval [lo, hi] for the min/max remainder bound
%   (mmscore.state.intervalRemainder; user rule 2026-10-01). CORA's interval
%   class does not round outward (DESIGN.md 7.4), so this one widens every
%   rounded operation by one ulp on each side (round-to-nearest errs by at most
%   half an ulp). abs, unary minus, min and max are exact and not widened.
%   Literals enter through oiv.lit, exact for integers of at most 15 digits,
%   otherwise widened by two ulps. Any operation it cannot bound (division by
%   an interval containing 0, a non-integer power, an unknown function) errors,
%   and the caller reports the remainder undefined.
    properties
        lo
        hi
    end
    methods
        function o = oiv(lo, hi)
            if nargin < 2, hi = lo; end
            if ~(lo <= hi), error('mmscore:state:oiv', 'empty interval [%g, %g]', lo, hi); end
            o.lo = lo; o.hi = hi;
        end
        function r = plus(a, b)
            [a, b] = mmscore.state.oiv.both(a, b);
            r = mmscore.state.oiv(dn(a.lo + b.lo), up(a.hi + b.hi));
        end
        function r = minus(a, b)
            [a, b] = mmscore.state.oiv.both(a, b);
            r = mmscore.state.oiv(dn(a.lo - b.hi), up(a.hi - b.lo));
        end
        function r = uminus(a)
            r = mmscore.state.oiv(-a.hi, -a.lo);
        end
        function r = uplus(a)
            r = a;
        end
        function r = times(a, b)
            [a, b] = mmscore.state.oiv.both(a, b);
            p = [a.lo * b.lo, a.lo * b.hi, a.hi * b.lo, a.hi * b.hi];
            if any(isnan(p)), error('mmscore:state:oiv', 'undefined product'); end
            r = mmscore.state.oiv(dn(min(p)), up(max(p)));
        end
        function r = mtimes(a, b)
            r = times(a, b);
        end
        function r = rdivide(a, b)
            [a, b] = mmscore.state.oiv.both(a, b);
            if b.lo <= 0 && b.hi >= 0
                error('mmscore:state:oiv', 'division by an interval containing 0');
            end
            q = [a.lo / b.lo, a.lo / b.hi, a.hi / b.lo, a.hi / b.hi];
            r = mmscore.state.oiv(dn(min(q)), up(max(q)));
        end
        function r = mrdivide(a, b)
            r = rdivide(a, b);
        end
        function r = power(a, n)
            if isa(n, 'mmscore.state.oiv')
                if n.lo ~= n.hi, error('mmscore:state:oiv', 'interval exponent'); end
                n = n.lo;
            end
            if n ~= round(n), error('mmscore:state:oiv', 'non-integer power %g', n); end
            if n < 0, r = rdivide(mmscore.state.oiv(1), power(a, -n)); return; end
            r = mmscore.state.oiv(1);
            for k = 1:n, r = times(r, a); end
            if mod(n, 2) == 0 && r.lo < 0, r = mmscore.state.oiv(0, r.hi); end   % x^even >= 0
        end
        function r = mpower(a, n)
            r = power(a, n);
        end
        function r = abs(a)
            if a.lo >= 0, r = a;
            elseif a.hi <= 0, r = mmscore.state.oiv(-a.hi, -a.lo);
            else, r = mmscore.state.oiv(0, max(-a.lo, a.hi));
            end
        end
        function r = min(a, b)
            [a, b] = mmscore.state.oiv.both(a, b);
            r = mmscore.state.oiv(min(a.lo, b.lo), min(a.hi, b.hi));
        end
        function r = max(a, b)
            [a, b] = mmscore.state.oiv.both(a, b);
            r = mmscore.state.oiv(max(a.lo, b.lo), max(a.hi, b.hi));
        end
        function r = sqrt(a)
            if a.lo < 0, error('mmscore:state:oiv', 'sqrt of an interval reaching below 0'); end
            r = mmscore.state.oiv(max(0, dn(dn(sqrt(a.lo)))), up(up(sqrt(a.hi))));
        end
    end
    methods (Static)
        function o = lit(s)
            d = str2double(s);
            nd = numel(regexprep(s, '[^0-9]', ''));
            if isempty(regexp(s, '[.eE]', 'once')) && nd <= 15
                o = mmscore.state.oiv(d);                      % an integer double holds exactly
            else
                o = mmscore.state.oiv(dn(dn(d)), up(up(d)));
            end
        end
        function [a, b] = both(a, b)
            if ~isa(a, 'mmscore.state.oiv'), a = mmscore.state.oiv(a); end
            if ~isa(b, 'mmscore.state.oiv'), b = mmscore.state.oiv(b); end
        end
    end
end

function y = dn(x)
    y = x - eps(x);
end

function y = up(x)
    y = x + eps(x);
end
