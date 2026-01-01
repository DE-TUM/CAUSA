function check_states(csvFile)
%CHECK_STATES  Compare CAUSA's delivered sets D_e of the new subjects with the oracle (expected.csv).
%   Start MATLAB in the CAUSA root and run startup first. Usage:
%     addpath subjects/aadl/run; check_states('subjects/aadl/expected.csv')
%   For every row: load the scenario, mmscore.state.compute, read D of the rule's element, compare with
%   [lo, hi] (relative tolerance 1e-9) and recompute the verdict (valhi: hi(D) <= bound; mag_arr:
%   hw(D) <= bound). Prints one line per row and a summary; writes <csvFile>_causa.csv next to it.
    if nargin < 1, csvFile = fullfile('subjects', 'aadl', 'expected.csv'); end
    T = readtable(csvFile, 'TextType', 'string', 'Delimiter', ',', 'VariableNamingRule', 'preserve');
    root = fileparts(csvFile);                            % subjects/aadl
    cache = containers.Map();
    n = height(T); okD = false(n, 1); okV = false(n, 1); lo = nan(n, 1); hi = nan(n, 1);
    for i = 1:n
        subj = char(T.subject(i)); sid = char(T.scenario(i));
        key = [subj '|' sid];
        if ~isKey(cache, key)
            f = fullfile(root, subj, [subj '_mms.json']);
            if any(strcmp(T.Properties.VariableNames, 'variant')) && T.variant(i) == "B"
                f = fullfile(root, subj, [subj '_mms_B.json']);    % variant B (MAPPING section 9)
            end
            sc = load_mms_scenario(f, sid);
            cache(key) = mmscore.state.compute(sc);
        end
        S = cache(key);
        e = mmscore.state.of(S, char(T.element(i)));
        if ~strcmp(e.D_status, 'ok')
            fprintf('%-60s %-12s D undefined (%s)\n', sid, char(T.kind(i)), e.D_status); continue;
        end
        lo(i) = e.D(1); hi(i) = e.D(2);
        tol = @(a, b) abs(a - b) <= 1e-9 * max(1, abs(b));
        okD(i) = tol(lo(i), T.lo(i)) && tol(hi(i), T.hi(i));
        if strcmp(T.kind(i), "valhi"), val = hi(i); else, val = (hi(i) - lo(i)) / 2; end
        v = "satisfied"; if val > T.bound(i), v = "violated"; end
        okV(i) = v == T.verdict(i);
        fprintf('%-60s %-30s %-8s D=[%.9g, %.9g] %s verdict %s %s\n', sid, char(T.flow(i)), char(T.kind(i)), ...
            lo(i), hi(i), ternary(okD(i), 'D ok', 'D DIFFERS'), v, ternary(okV(i), 'ok', 'DIFFERS'));
    end
    fprintf('\n%d rows: D agrees on %d, verdict agrees on %d\n', n, sum(okD), sum(okV));
    T.causa_lo = lo; T.causa_hi = hi; T.causa_D_agrees = okD; T.causa_verdict_agrees = okV;
    writetable(T, strrep(csvFile, '.csv', '_causa.csv'));
end

function s = ternary(c, a, b)
    if c, s = a; else, s = b; end
end
