function Z = fromInterval(lo, hi)
% FROMINTERVAL - interval uncertainty as CZ (Sec. 4.1 "Intervals", design
% rule 1): midpoint center, one diagonal half-width generator per dimension
% with hi > lo; zero-width dimensions carry no uncertainty and no ID.
% Mints one ID per generator (design rule 3).

if ~(isnumeric(lo) && isnumeric(hi) && iscolumn(lo) && isequal(size(lo), size(hi)))
    error('mms:dimension_mismatch', 'lo and hi must be equal-size column vectors.');
end
if any(lo > hi)
    error('mms:invalid_interval', 'lo must be <= hi in every dimension.');
end

lo = double(lo); hi = double(hi);
n = size(lo, 1);
c = (lo + hi) / 2;
hw = (hi - lo) / 2;
sel = find(hw > 0);
gamma = numel(sel);
G = zeros(n, gamma);
for j = 1:gamma
    G(sel(j), j) = hw(sel(j));
end
ids = mms.id.mint(gamma);
Z = mms.rep.CZ(c, G, zeros(0, gamma), zeros(0, 1), ids);
end
