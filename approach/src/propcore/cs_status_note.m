function out = cs_status_note(op, val)
%CS_STATUS_NOTE  Side channel from a CS_Types cs_func to runScenario (OD2b C6b/C6c).
%
%   cs_status_note('reset')            clear, before a cs_func call
%   cs_status_note('set', 'and_failed') record that the call could not decide
%                                      an intersection (and_ threw, or CORA
%                                      decided neither empty nor non-empty)
%   s = cs_status_note('get')          '' or the recorded status
%
%   A cs_func returns sets only; a set cannot carry "undecided". runScenario
%   reads this after the call and puts the target in results.guarantee.undecided.
    persistent S
    if isempty(S), S = ''; end
    out = S;
    switch op
        case 'reset', S = ''; out = '';
        case 'set',   S = val; out = S;
        case 'get'
    end
end
