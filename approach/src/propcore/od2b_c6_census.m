function od2b_c6_census(kind, line, Z)
%OD2B_C6_CENSUS  C6 census: a CS_Types site is about to replace a set by a
%   point at the origin (eval_fix/od2b/PREREG.md §1.2, §4).
%
%   KIND  'a' (after isEmptyCompat), 'b' (failed and_), 'c' (distance heuristic)
%   LINE  the replacement's line in CS_Types.m at a8336cc
%   Z     the set being replaced (kind 'a'), or [] when there is none
%
%   For kind 'a' it re-runs isEmptyCompat's layers, read-only, and records the
%   first that fires (1 representsa, 2 origin marker, 3 interval, 4 generator
%   mass), with the centre norm and the generator mass, so a point at a
%   non-zero value being called empty is visible. Off unless MMSCORE_CATCH_LOG
%   is set; never changes a value.
    if isempty(getenv('MMSCORE_CATCH_LOG')), return; end
    layer = 0; cn = NaN; gm = NaN;
    if ~isempty(Z)
        try, cn = norm(Z.c); catch, end
        try, gm = sum(abs(Z.G(:))); catch, end
        try, if representsa(Z, 'emptySet'), layer = 1; end, catch, end
        if layer == 0
            try, if norm(Z.c) < 1e-10 && size(Z.G, 2) == 0, layer = 2; end, catch, end
        end
        if layer == 0
            try, I = interval(Z); if any(infimum(I) > supremum(I)), layer = 3; end, catch, end
        end
        if layer == 0
            try, if size(Z.G, 2) > 0 && sum(abs(Z.G(:))) < 1e-10, layer = 4; end, catch, end
        end
    end
    od2b_census(sprintf('C6%s:CS_Types:%d', kind, line), 'layer=%d cnorm=%.17g genmass=%.17g', layer, cn, gm);
end
