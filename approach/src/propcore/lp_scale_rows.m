function [A, b, r] = lp_scale_rows(A, b)
%LP_SCALE_ROWS  Divide every constraint row and its right-hand side by the
%   row's largest absolute entry (eval_fix/lp_scaling/PREREG.md §1). The set
%   {xi : A xi = b} (or A xi <= b) is unchanged. A row whose largest entry is
%   0 is left as it is: every site decides vacuous rows itself.
%   R returns the factors, 1 for a row left as it was.
    b = b(:);
    r = ones(size(A, 1), 1);
    if isempty(A) || size(A, 1) == 0, return; end
    m = max(abs(A), [], 2);
    k = m > 0;
    r(k) = m(k);
    A(k, :) = A(k, :) ./ r(k);
    b(k) = b(k) ./ r(k);
end
