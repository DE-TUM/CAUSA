function cz = toCZ(c, G, A, b, ids)
%MMSCORE.ADAPT.TOCZ  Build an mms.rep.CZ from (c,G,A,b), minting fresh ids.
%   The ONLY place MMSCORE constructs an iFS constrained zonotope from raw
%   parts. Undeclared A/b default to empty.
    if nargin < 3, A = []; end
    if nargin < 4, b = []; end
    if isempty(G), G = zeros(numel(c), 0); end
    p = size(G, 2);
    [A, b] = cz_norm_Ab(A, b, p); % OD2b B4: rows, not isempty (m x 0 keeps its rows; shape mismatch is loud)
    if nargin < 5 || isempty(ids)
        ids = mmscore.adapt.freshIds(p);
    elseif numel(ids) ~= p
        error('mmscore:toCZ:IdWidth', ...
            ['%d factor ids for %d generator columns. The id vector labels ' ...
             'the columns of G and must have one entry each.'], numel(ids), p);
    end
    cz = mms.rep.CZ(c, G, A, b, ids(:)');
end
