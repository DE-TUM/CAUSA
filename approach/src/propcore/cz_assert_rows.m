function cz_assert_rows(A, site)
%CZ_ASSERT_ROWS  Loud guard at a constraint-emptiness site left UNFIXED by
%   design (OD2b amendment B4).
%
%   cz_assert_rows(A, SITE)
%
%   The idiom isempty(A) is true for an m x 0 block -- rows that reference no
%   generator -- and a site using it reads those rows (0 = b_i, infeasible when
%   b_i ~= 0) as "no constraints". The sites the third after-run reaches were
%   fixed (cz_norm_Ab / row counts). The rest were not reached on v2 and are
%   left as they are; this assertion makes that classification hold on any
%   corpus: it raises mmscore:cz:zeroColumnRows the moment such a site receives
%   an m x 0 block, the only input on which its idiom and the row count
%   disagree. It never fires on a block with no rows or with columns.
    if size(A, 1) > 0 && size(A, 2) == 0
        error('mmscore:cz:zeroColumnRows', ...
            ['%s: constraint block with %d rows and 0 columns reached a site that reads ' ...
             'isempty(A) as unconstrained (OD2b B4: unreached on v2, unfixed by design). Fix this site.'], ...
            site, size(A, 1));
    end
end
