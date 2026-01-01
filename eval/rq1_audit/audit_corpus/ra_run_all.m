function ra_run_all()
%RA_RUN_ALL  Fixtures first; the v2 runs only if every fixture matches.
    fprintf('MATLAB %s, started %s\n', version, datestr(now, 31));
    nMismatch = ra_run_fixtures();
    if nMismatch ~= 0
        fprintf('v2 runs SKIPPED: %d mismatching fixture items\n', nMismatch);
        return;
    end
    ra_run_v2();
    fprintf('done %s\n', datestr(now, 31));
end
