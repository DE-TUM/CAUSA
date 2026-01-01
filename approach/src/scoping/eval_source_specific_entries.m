function [st, tf, T] = eval_source_specific_entries(pred, per_source, scenario, mag)
%EVAL_SOURCE_SPECIFIC_ENTRIES  Evaluate a source_specific rule entry by entry
%   (OD2, eval_fix/od2/PREREG.md §1.3).
%
%   [st, tf, T] = eval_source_specific_entries(pred, per_source, scenario)
%       INVARIANT reading: each root entry s is evaluated against its own
%       contribution a_e(s) from PER_SOURCE (delivered_extent). A root that
%       does not appear in PER_SOURCE has no path to e: a_e(s) = 0, a DEFINED
%       value (fact F2), and it is evaluated as 0.
%   [...] = eval_source_specific_entries(pred, [], scenario, mag)
%       GUARD reading: every entry is evaluated against the single magnitude
%       MAG (rho~_e).
%
%   ST  'ok' | 'malformed' (an entry names a non-root: the rule is undefined
%       as a whole, whatever its root entries give) | 'undefined' (a reading
%       it uses is undefined: NaN contribution or magnitude, or
%       PER_SOURCE = NaN meaning delivered_extent failed).
%   TF  true only when ST is 'ok' and every entry holds; false otherwise
%       (an undefined or malformed rule never holds).
%   T   one row per entry: source, kind, a (the value evaluated; NaN when
%       none), eps (the entry's norm_threshold epsilon, NaN otherwise),
%       result 'holds' | 'violated' | 'undefined' | '-' (non-root entries are
%       not evaluated). The report lists T for every malformed rule, so a
%       violating root entry stays visible next to the undefined verdict.
    if nargin < 4, mag = []; end
    guard = ~isempty(mag);
    K = source_entry_kinds(pred, scenario);
    T = struct('source', {}, 'kind', {}, 'a', {}, 'eps', {}, 'result', {});
    st = 'ok'; tf = true;
    if isempty(K), st = 'undefined'; tf = false; return; end
    per_failed = ~guard && isnumeric(per_source) && isscalar(per_source) && isnan(per_source);
    for i = 1:numel(K)
        p = pred.entries(i).predicate;
        e = NaN; if isfield(p, 'epsilon'), e = p.epsilon; end
        row = struct('source', K(i).source, 'kind', K(i).kind, 'a', NaN, 'eps', e, 'result', '-');
        if strcmp(K(i).kind, 'root')
            if guard
                a = mag;
            elseif per_failed
                a = NaN;
            else
                a = 0;                                   % no path: a defined zero
                for j = 1:numel(per_source)
                    if strcmp(per_source(j).source, K(i).source)
                        a = per_source(j).contribution; break;
                    end
                end
            end
            row.a = a;
            [ok, s] = evaluate_rule(p, [], a);
            if ~strcmp(s, 'ok')
                row.result = 'undefined';
                if strcmp(st, 'ok'), st = 'undefined'; end
            elseif ok
                row.result = 'holds';
            else
                row.result = 'violated';
            end
        else
            st = 'malformed';
        end
        T(end + 1) = row; %#ok<AGROW>
    end
    if ~strcmp(st, 'ok')
        tf = false;
    else
        tf = all(strcmp({T.result}, 'holds'));
    end
end
