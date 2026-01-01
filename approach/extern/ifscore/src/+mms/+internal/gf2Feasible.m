function [tf, xi] = gf2Feasible(A, b)
% GF2FEASIBLE - exact Gaussian elimination over GF(2) (App. F.1): decide
% whether A*xi = b (mod 2) has a solution; return one solution if so.
% A: m x g (0/1), b: m x 1 (0/1). Exact by construction, no tolerance.

mms.instr.bump('gf2elim');   % category 5: GF(2) elimination calls
M = mod([double(A), double(b)], 2);
[m, cols] = size(M);
g = cols - 1;

row = 1;
pivCol = zeros(1, 0);
for col = 1:g
    piv = find(M(row:end, col), 1) + row - 1;
    if isempty(piv), continue; end
    M([row piv], :) = M([piv row], :);
    elim = find(M(:, col));
    elim(elim == row) = [];
    M(elim, :) = mod(M(elim, :) + M(row, :), 2);
    pivCol(end+1) = col; %#ok<AGROW>
    row = row + 1;
    if row > m, break; end
end

% inconsistent row: 0...0 | 1
tf = ~any(all(M(:, 1:g) == 0, 2) & M(:, g+1) == 1);

xi = [];
if tf && nargout > 1
    % M is in reduced row echelon form (elimination above and below the
    % pivot); with free variables at 0, each pivot equals its rhs.
    xi = false(g, 1);
    for i = 1:numel(pivCol)
        xi(pivCol(i)) = logical(M(i, g+1));
    end
end
end
