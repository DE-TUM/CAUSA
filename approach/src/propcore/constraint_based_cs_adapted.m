function Z_new = constraint_based_cs_adapted(Z_source, Z_target, d_max, F_act, direction)
% CONSTRAINT_BASED_CS_ADAPTED  Adapter for CS_Types.constraintBased_cs.
%
% SIGNATURE MISMATCH — this UPR does not fit (Z_source, Z_target, F, f) -> Z_new.
% Actual signature: constraintBased_cs(ZB, ZC_old, d_max, F_act, f_act)
%
% Adapter convention:
%   - F argument is repurposed as d_max (scalar threshold on dim 1)
%   - f argument is repurposed as F_act (action matrix, n×n)
%   - f_act is fixed to zeros inside this adapter
%   - Returns Y_safe (unchanged part); Y_viol_act is discarded
%
% PREFERRED: use a closure to capture d_max and F_act explicitly:
%   d_max  = 301.0;
%   F_act  = [0.995 0; 0 1.0];
%   f_act  = [-0.08; 0];
%   cs_func = @(Zs, Zt, ~, ~) constraint_based_cs_closure(Zs, Zt, d_max, F_act, f_act);
%
% See instrumentation/cs_adapters.m for the closure pattern.

    % Use F as d_max (scalar) and f as F_act for minimally-adapated call.
    % f_act is zero (no offset applied to action).
    % DIRECTION ('le' | 'ge') is required: the split must keep the rule's own
    % direction (2026-09-30; '>=' used to be split as '<=').
    if nargin < 5 || ~any(strcmp(direction, {'le', 'ge'}))
        error('constraint_based_cs_adapted:direction', 'direction must be ''le'' or ''ge''.');
    end
    f_act = zeros(size(Z_source.c, 1), 1);
    [Z_new, ~] = CS_Types.constraintBased_cs(Z_source, Z_target, d_max, F_act, f_act, ...
                                             struct('direction', direction));
end

function Z_new = constraint_based_cs_closure(Z_source, Z_target, d_max, F_act, f_act)
% CONSTRAINT_BASED_CS_CLOSURE  Closure-friendly form — all params pre-bound.
% Use this when constructing the cs_func handle passed to propagation_wrapper:
%
%   d_max  = 301.0;
%   F_act  = [0.995 0; 0 1.0];
%   f_act  = [-0.08; 0];
%   cs_func = @(Zs, Zt, ~, ~) constraint_based_cs_closure(Zs, Zt, d_max, F_act, f_act);
%
% Attribution note: the effective transformation applied to uncertainty is F_act
% (the action map), not an identity. Use F_act as the F argument when computing
% A^(k+1) = F * A^(k) in propagation_wrapper Phase 2.
% This requires propagation_wrapper to know which F to use — open design question.
% For Phase 1 tracing, the UPR is logged with upr_type='constraint_based'.

    [Z_new, ~] = CS_Types.constraintBased_cs(Z_source, Z_target, d_max, F_act, f_act);
end
