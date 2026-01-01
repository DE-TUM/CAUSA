function bump(cat)
% BUMP - increment one operation-category counter (Section 11). No-op when
% instrumentation is disabled (the default). Semantics-neutral: counting
% only. cat is one of coupling/projection/intersect/lp/gf2elim/branch.
mms.internal.instrCounter('bump', cat);
end
