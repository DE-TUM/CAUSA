function od2b_f32_census(site, A, b)
%OD2B_F32_CENSUS  Census line when A is all-zero with some b ~= 0, i.e. the
%   EMPTY set that an "all-zero A = unconstrained" test reads as free
%   (OD2b F32 twin, unchanged by design; eval_fix/od2b/PREREG.md B1/B2).
%   No-op unless MMSCORE_CATCH_LOG is set; never changes a value.
    if isempty(getenv('MMSCORE_CATCH_LOG')) || size(A, 1) == 0 || isempty(b), return; end % OD2b B4: rows, not isempty
    if all(A(:) == 0) && any(b(:) ~= 0)
        od2b_census(['F32:' site], 'all-zero A, max|b|=%.17g', max(abs(b(:))));
    end
end
