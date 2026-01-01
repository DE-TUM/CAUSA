function stamp_new(fn)
%STAMP_NEW  Create (or truncate) FN with the form-H provenance header that
%   mmscore.runProvenance writes (rule-audit docs/PROVENANCE.md, Provenance stamps).
%   Every output file of this session is opened through here or through
%   mmscore.runProvenance(fid) directly, before its first row.
    f = fopen(fn, 'w');
    if f < 0, error('stamp_new:open', 'cannot open %s', fn); end
    mmscore.runProvenance(f);
    fclose(f);
end
