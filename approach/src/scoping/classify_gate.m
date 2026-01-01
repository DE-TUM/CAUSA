function c = classify_gate(allowed, status)
%CLASSIFY_GATE  One gate outcome as 'allowed' | 'conflict' | 'undefined'
%   (OD2, eval_fix/od2/PREREG.md §1.2). An outcome whose status is not 'ok'
%   (undefined magnitude, malformed rule) is UNDEFINED -- never a conflict,
%   even though the gate blocks it.
    if nargin < 2 || isempty(status), status = 'ok'; end
    if ~strcmp(status, 'ok')
        c = 'undefined';
    elseif allowed
        c = 'allowed';
    else
        c = 'conflict';
    end
end
