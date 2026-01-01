function [idsU, locs] = unionIds(idsCell)
% UNIONIDS - identity-aware column alignment (design rule 3): union of id
% rows preserving first-appearance order; locs{i}(j) is the column of
% idsCell{i}(j) in the union. Shared IDs map to ONE shared column
% (Def. 5: all projections share the same coefficient).

idsU = zeros(1, 0, 'int64');
for i = 1:numel(idsCell)
    fresh = idsCell{i}(~ismember(idsCell{i}, idsU));
    idsU = [idsU, fresh]; %#ok<AGROW>
end
locs = cell(size(idsCell));
for i = 1:numel(idsCell)
    [~, locs{i}] = ismember(idsCell{i}, idsU);
end
end
