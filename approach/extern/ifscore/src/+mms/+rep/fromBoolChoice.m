function L = fromBoolChoice(nb)
% FROMBOOLCHOICE - nb unresolved binary design choices as a logical zonotope
% (Sec. 4.1 "Binary variables", Def. 4, design rule 1): c = 0, G = I over
% GF(2), spanning the full cube. Mints one ID per choice (design rule 3).

if ~(isnumeric(nb) && isscalar(nb) && nb >= 1 && mod(nb, 1) == 0)
    error('mms:dimension_mismatch', 'nb must be a positive integer.');
end
ids = mms.id.mint(nb);
L = mms.rep.LZ(false(nb, 1), logical(eye(nb)), ids);
end
