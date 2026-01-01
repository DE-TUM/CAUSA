function err = sourceScalingError(r_e, a_e_s, k, r_measured)
%MMSCORE.EVAL.SOURCESCALINGERROR  Signed error of the source-scaling prediction.
%
%   err = SOURCESCALINGERROR(r_e, a_e_s, k, r_measured)
%
%       err = [ r_e - (1-k) * a_e(s) ] - r_measured(s, k)
%
%   SIGNED, and computed from the four inputs directly. It is deliberately NOT
%   expressed through any identity that would make it zero by construction:
%   the whole point of the measurement is that the prediction is wrong under
%   coupling, so an implementation that cannot produce a non-zero value would
%   answer its own question.
%
%   Sign convention: positive means the prediction OVERSTATES the reduction
%   (it predicts a larger remaining extent than propagation delivers); negative
%   means it understates it. Under strong positive dependence between a pair of
%   sources the error goes sharply negative, because the equation assumes each
%   source can be removed independently while the architecture keeps the
%   partner's full magnitude in place.
%
%   k = 0 is full removal, so the prediction reduces to r_e - a_e(s).
%
%   NaN in any input propagates to NaN, which is the correct reading for a
%   candidate whose extent is undefined rather than zero.

    err = (r_e - (1 - k) .* a_e_s) - r_measured;
end
