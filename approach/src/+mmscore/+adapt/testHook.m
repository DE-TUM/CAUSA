function v = testHook(name, val)
%MMSCORE.ADAPT.TESTHOOK  Test-only switches (OD2b PREREG §1.1, §2). Off by default.
%
%   mmscore.adapt.testHook(NAME, VAL)  set a hook
%   v = mmscore.adapt.testHook(NAME)   its value, [] when unset
%   mmscore.adapt.testHook()           clear every hook
%
%   Hooks used:
%     'force_lp_error'          true -> the r_e / rho LP throws (C4)
%     'force_writeback_status'  'solver_fail' | 'infeasible' -> overrides
%                               lp_dim_halfwidth's status inside andSelective (C3)
%   No production run sets a hook; with none set every call site is a no-op.
    persistent H
    if isempty(H), H = struct(); end
    if nargin == 0, H = struct(); v = []; return; end
    if nargin >= 2, H.(name) = val; v = val; return; end
    v = [];
    if isfield(H, name), v = H.(name); end
end
