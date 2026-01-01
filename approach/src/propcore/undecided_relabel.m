function st = undecided_relabel(results, sym, st)
%UNDECIDED_RELABEL  OD2b C3 (eval_fix/od2b/PREREG.md §1.1).
%
%   st = undecided_relabel(results, sym, st)
%
%   The empty marker 0*xi = 1 is the same row whether a writeback found the
%   set EMPTY or the solver could not decide it, so every LP downstream reports
%   both as infeasible. results.guarantee.undecided names the elements where
%   the second can be the cause (the target of a solver_failed / and_failed
%   event and everything downstream of it). At those elements an 'empty' or
%   'infeasible' status is reported as 'solver_failed' -- undefined, and
%   never counted as empty or infeasible. Any other status passes unchanged.
    if ~any(strcmp(st, {'empty', 'infeasible'})), return; end
    if isstruct(results) && isfield(results, 'guarantee') && isfield(results.guarantee, 'undecided') ...
            && any(strcmp(results.guarantee.undecided, sym))
        st = 'solver_failed';
    end
end
