function [tf, xi] = fieldFeasible(field, A, b)
% FIELDFEASIBLE - library-side exact decision of A*xi = b over a finite
% field (Gate 10.3), by Gaussian elimination written against the
% mms.field.Field interface. This is the field-generic generalization of
% mms.internal.gf2Feasible (which stays as the GF(2)/logical fast path
% for the LZ representation). It is DISTINCT from the test harness's
% reloracle.gfEliminate - the independent oracle shares no code with this.
% Exact; no tolerance over a finite field. Returns a solution xi (free
% variables = field zero) when feasible.

M = [A, b];
[m, cols] = size(M);
g = cols - 1;
z = field.zero(1, 1);
row = 1;
pivCol = zeros(1, 0);
for col = 1:g
    piv = 0;
    for i = row:m
        if ~isequal(M(i, col), z)
            piv = i; break;
        end
    end
    if piv == 0, continue; end
    M([row piv], :) = M([piv row], :);
    % normalize pivot row: multiply by inverse of the pivot
    M(row, :) = field.mul(repmat(field.inv(M(row, col)), 1, cols), M(row, :));
    for i = 1:m
        if i ~= row && ~isequal(M(i, col), z)
            factor = M(i, col);
            M(i, :) = field.sub(M(i, :), ...
                field.mul(repmat(factor, 1, cols), M(row, :)));
        end
    end
    pivCol(end+1) = col; %#ok<AGROW>
    row = row + 1;
    if row > m, break; end
end

tf = true;
for i = 1:m
    if all(arrayfun(@(c) isequal(M(i, c), z), 1:g)) && ~isequal(M(i, g+1), z)
        tf = false; break;
    end
end

xi = [];
if tf && nargout > 1
    xi = field.zero(g, 1);
    for i = 1:numel(pivCol)
        xi(pivCol(i)) = M(i, g+1);
    end
end
end
