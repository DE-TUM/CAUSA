function [f, s] = lp_scale_objective(f)
%LP_SCALE_OBJECTIVE  Divide the objective by its largest absolute entry
%   (eval_fix/lp_scaling/PREREG.md §1); the caller multiplies the optimum
%   back by S. An all-zero objective is returned unchanged with S = 1.
    s = max(abs(f(:)));
    if isempty(s) || s == 0, s = 1; return; end
    f = f / s;
end
