function [A, b] = fieldRelationCoupling(Fd, c, G, rowsS, rowsT, Hs, Ht, h)
% FIELDRELATIONCOUPLING - the discrete-field mirror of
% mms.internal.relationCoupling (Gate 9.3, non-negotiable 7): a binary
% relation R = {(x_s,x_t) | Hs x_s (+) Ht x_t = h} over the field Fd
% contributes, to a joint set with center c and generator matrix G over
% the joint coefficient space, the rows obtained by substituting
% x = c (+) G xi:
%
%   (Hs G(rowsS,:) (+) Ht G(rowsT,:)) xi = h - Hs c(rowsS) - Ht c(rowsT).
%
% All arithmetic goes through the mms.field.Field handle - no inline
% modular arithmetic (over GF(2) the subtraction equals addition). Both
% mms.prop.boolCompatibility and the discrete conjunction reuse this one
% construction so a single relational semantics exists per field.

mms.instr.bump('coupling');   % category 1: relational coupling / joint construction
A = Fd.add(Fd.matmul(Hs, G(rowsS, :)), Fd.matmul(Ht, G(rowsT, :)));
b = Fd.sub(h, Fd.add(Fd.matmul(Hs, c(rowsS)), Fd.matmul(Ht, c(rowsT))));
end
