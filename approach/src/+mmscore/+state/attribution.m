function A = attribution(S, symbol, export)
%ATTRIBUTION  a_e(s) for every source s and a_e(lambda), on the same system as
%   D_e (S8; [12.1-L4]): the xi-range LP with the objective masked to the
%   owner's columns. Returns a struct with fields .sources (cellstr), .a
%   (one per source), .a_lambda, .r_e (= hw(D_e)).
%   A source that does not reach e gets exactly 0 (its columns are absent).
%   Contributions are relative to e's designated defining relation (SEMANTICS
%   12.9); with several equations and none marked they are undefined.
%   EXPORT (optional, default false): A.lp records every masked LP instance
%   (owner, g, R, rhs, lo, hi) for the certificate check.
    if nargin < 3, export = false; end
    st = mmscore.state.of(S, symbol);
    if strcmp(st.designation, 'missing')            % SEMANTICS 12.9: no fallback
        error('mmscore:state:undefined', ...
            'contributions of "%s" are undefined: designation_missing (several determining equations, none marked "defining")', symbol);
    end
    sys = mmscore.state.system(S, symbol);
    own = sys.owner;
    isLam = startsWith(own, 'lambda:');
    srcs = unique(own(~isLam & ~cellfun(@isempty, own)), 'stable');
    A = struct('sources', {srcs}, 'a', zeros(1, numel(srcs)), 'a_lambda', 0, ...
               'r_e', mmscore.state.hw(st, 'D'), 'status', 'ok');
    A.lp = struct('owner', {}, 'lp', {});
    for k = 1:numel(srcs)
        A.a(k) = masked(strcmp(own, srcs{k}), srcs{k});
    end
    A.a_lambda = masked(isLam, 'lambda');

    function h = masked(mask, name)
        g = sys.g .* mask;
        if ~any(g), h = 0; return; end
        [lo, hi, stt, lp] = mmscore.state.xiRange(g, 0, sys.R, sys.rhs, export);
        if export, A.lp(end+1) = struct('owner', name, 'lp', lp); end
        if ~strcmp(stt, 'ok')
            error('mmscore:state:undefined', 'attribution LP for "%s": %s', symbol, stt);
        end
        h = (hi - lo) / 2;
    end
end
