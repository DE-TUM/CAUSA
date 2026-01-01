function out = lp_record(site, g, A, b, value, n_cancelled)
%LP_RECORD  Export hook for the certificate check (eval_fix/lp_scaling/
%   PREREG.md §5). A no-op unless recording has been switched on:
%       lp_record('__start__')          start (clears the buffer)
%       R = lp_record('__stop__')       stop, return the recorded instances
%   Each instance holds the ORIGINAL (unscaled) xi-space data g, A, b of one
%   LP, the value MMSCORE reported from it (a half-width), the number of
%   entries amendment A2 treated as cancelled, and the context label the
%   caller set with setappdata(0, 'MMSCORE_LP_CTX', label).
    persistent buf on
    out = [];
    if ischar(site) && strcmp(site, '__start__'), buf = {}; on = true; return; end
    if ischar(site) && strcmp(site, '__stop__'), out = buf; buf = {}; on = false; return; end
    if isempty(on) || ~on, return; end
    if nargin < 6, n_cancelled = 0; end
    ctx = getappdata(0, 'MMSCORE_LP_CTX');
    cz_assert_rows(A, 'src/propcore/lp_record.m:17');   % OD2b B4: unreached on v2, unfixed by design; loud if an m x 0 block arrives
    if isempty(A), A = zeros(0, numel(g)); b = zeros(0, 1); end
    buf{end + 1} = struct('site', site, 'ctx', char(ctx), 'g', full(double(g(:)')), ...
        'A', full(double(A)), 'b', full(double(b(:))), 'value', double(value), ...
        'n_cancelled', double(n_cancelled));
end
