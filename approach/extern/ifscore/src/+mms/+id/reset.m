function reset()
% RESET - reset the identity counter to 0. Test fixtures and session start
% only; never called by library code (API.md 1).

mms.internal.idCounter('reset', 0);
end
