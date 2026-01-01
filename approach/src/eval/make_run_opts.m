function run_opts = make_run_opts(src, rule)
%MAKE_RUN_OPTS  Canonical run options for run_mms_scenario / run_scenario_direct.
%
%   run_opts = make_run_opts()            — quiet run, empty scoping rule
%   run_opts = make_run_opts(src)         — copy forward/query symbols from src
%   run_opts = make_run_opts(src, rule)   — with an explicit scoping rule
%
%   src is any struct that may carry forward_symbol / query_symbol fields
%   (a cfg.domains entry, a method_opts struct, ...). Replaces the
%   struct('verbose', false, 'stop_on_error', false, ...) boilerplate that
%   was copy-pasted across the evaluation scripts.

    if nargin < 2 || isempty(rule), rule = scoping_rule({}); end

    run_opts = struct( ...
        'verbose',       false, ...
        'stop_on_error', false, ...
        'scoping_rule',  rule);

    if nargin >= 1 && ~isempty(src)
        if isfield(src, 'forward_symbol') && ~isempty(src.forward_symbol)
            run_opts.forward_symbol = src.forward_symbol;
        end
        if isfield(src, 'query_symbol') && ~isempty(src.query_symbol)
            run_opts.query_symbol = src.query_symbol;
        end
    end
end
