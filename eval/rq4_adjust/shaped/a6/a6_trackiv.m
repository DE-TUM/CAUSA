classdef a6_trackiv
%A6_TRACKIV  Amendment A6, step-1 check (d) only: round-to-nearest interval arithmetic (as
%   mmscore.state.niv) that logs the magnitude max(|lo|, |hi|) of every operation's result, in
%   evaluation order, to the global A6_TRACK. Evaluating the same min/max error term at k and
%   at k = 1 and pairing the logs by position gives the ratio of each intermediate value's
%   magnitude at k over its magnitude at 1. Not used by the tool.
    properties
        lo
        hi
    end
    methods
        function o = a6_trackiv(lo, hi)
            if nargin < 2, hi = lo; end
            o.lo = lo; o.hi = hi;
            global A6_TRACK %#ok<GVMIS>
            A6_TRACK(end + 1) = max(abs(lo), abs(hi));
        end
        function r = plus(a, b), [a, b] = a6_trackiv.both(a, b); r = a6_trackiv(a.lo + b.lo, a.hi + b.hi); end
        function r = minus(a, b), [a, b] = a6_trackiv.both(a, b); r = a6_trackiv(a.lo - b.hi, a.hi - b.lo); end
        function r = uminus(a), r = a6_trackiv(-a.hi, -a.lo); end
        function r = uplus(a), r = a; end
        function r = times(a, b)
            [a, b] = a6_trackiv.both(a, b);
            p = [a.lo * b.lo, a.lo * b.hi, a.hi * b.lo, a.hi * b.hi];
            r = a6_trackiv(min(p), max(p));
        end
        function r = mtimes(a, b), r = times(a, b); end
        function r = rdivide(a, b)
            [a, b] = a6_trackiv.both(a, b);
            q = [a.lo / b.lo, a.lo / b.hi, a.hi / b.lo, a.hi / b.hi];
            r = a6_trackiv(min(q), max(q));
        end
        function r = mrdivide(a, b), r = rdivide(a, b); end
        function r = power(a, n)
            if isa(n, 'a6_trackiv'), n = n.lo; end
            if n < 0, r = rdivide(a6_trackiv(1), power(a, -n)); return; end
            r = a6_trackiv(1);
            for k = 1:n, r = times(r, a); end
            if mod(n, 2) == 0 && r.lo < 0, r = a6_trackiv(0, r.hi); end
        end
        function r = mpower(a, n), r = power(a, n); end
        function r = abs(a)
            if a.lo >= 0, r = a;
            elseif a.hi <= 0, r = a6_trackiv(-a.hi, -a.lo);
            else, r = a6_trackiv(0, max(-a.lo, a.hi));
            end
        end
        function r = min(a, b), [a, b] = a6_trackiv.both(a, b); r = a6_trackiv(min(a.lo, b.lo), min(a.hi, b.hi)); end
        function r = max(a, b), [a, b] = a6_trackiv.both(a, b); r = a6_trackiv(max(a.lo, b.lo), max(a.hi, b.hi)); end
        function r = sqrt(a), r = a6_trackiv(sqrt(max(0, a.lo)), sqrt(a.hi)); end
    end
    methods (Static)
        function o = lit(s)
            o = a6_trackiv(str2double(s));
            global A6_TRACK A6_LITIDX %#ok<GVMIS>
            A6_LITIDX(end + 1) = numel(A6_TRACK);             % this log entry is a literal
        end
        function [a, b] = both(a, b)
            if ~isa(a, 'a6_trackiv'), a = a6_trackiv(a); end
            if ~isa(b, 'a6_trackiv'), b = a6_trackiv(b); end
        end
    end
end
