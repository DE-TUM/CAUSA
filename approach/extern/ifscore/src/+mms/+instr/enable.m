function prev = enable(tf)
% ENABLE - turn operation-category instrumentation on/off (Section 11).
% Returns the new state. Default is OFF, so the core library and suite are
% unaffected unless a caller (the evaluation) opts in.
if nargin < 1, tf = true; end
prev = mms.internal.instrCounter('enable', tf);
end
