function [A, b] = relationCoupling(c, G, rowsS, rowsT, Hs, Ht, h)
% RELATIONCOUPLING - the single joint-coupling construction shared by
% mms.prop.compatibility (pairwise Gate 2) and mms.prop.conjoin (any-graph).
% A binary affine relation R = {(x_s,x_t) | H_s x_s + H_t x_t = h}
% contributes, to a joint constrained zonotope over the stacked/product
% space with center c and generator matrix G (ALL columns), the constraint
% rows obtained by substituting x = c + G*eta:
%
%   H_s (c(rowsS) + G(rowsS,:) eta) + H_t (c(rowsT) + G(rowsT,:) eta) = h
%   =>  (H_s G(rowsS,:) + H_t G(rowsT,:)) eta = h - H_s c(rowsS) - H_t c(rowsT).
%
% rowsS / rowsT are the ambient row ranges of the source / target blocks
% inside the joint set. There is a single relational semantics here; both
% callers reuse it so they cannot drift apart.

mms.instr.bump('coupling');   % category 1: relational coupling / joint construction
A = Hs * G(rowsS, :) + Ht * G(rowsT, :);
b = h - Hs * c(rowsS) - Ht * c(rowsT);
end
