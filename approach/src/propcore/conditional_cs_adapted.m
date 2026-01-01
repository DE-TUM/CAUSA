function Z_new = conditional_cs_adapted(Z_source, Z_target, F, f)
% CONDITIONAL_CS_ADAPTED  Adapter for CS_Types.conditional_cs.
%
% CS_Types.conditional_cs returns [ZC_V_new, ZC_V_new_safe] — Z_new first.
% Discards Z_safe and returns Z_new as the single output matching
% propagation_wrapper's signature.

    [Z_new, ~] = CS_Types.conditional_cs(Z_source, Z_target, F, f);
end
