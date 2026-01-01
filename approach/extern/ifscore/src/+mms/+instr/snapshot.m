function s = snapshot()
% SNAPSHOT - current operation-category counts as a struct (Section 11).
s = mms.internal.instrCounter('snapshot', 0);
end
