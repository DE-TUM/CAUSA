function order = schedule(sys, root)
% SCHEDULE - deterministic inward UPR order for the two-sweep schedule
% (Sec. 6.1): UPRs sorted by the depth of their deepest incident node,
% descending (leaves -> root); the outward sweep is the reverse. Each tree
% component is rooted at its lowest model index unless a root is given.
%
% Requires (B1); callers check isForest first.

[edges, nNodes] = mms.graph.expandedEdges(sys);
nModels = numel(sys.models);

% adjacency
adj = cell(1, nNodes);
for e = 1:size(edges, 1)
    adj{edges(e,1)}(end+1) = edges(e,2);
    adj{edges(e,2)}(end+1) = edges(e,1);
end

depth = -ones(1, nNodes);
if nargin >= 2 && ~isempty(root)
    roots = root;
else
    roots = [];
end
for start = [roots, 1:nNodes]                  % explicit root first
    if start > nNodes || depth(start) >= 0, continue; end
    depth(start) = 0;
    queue = start;
    while ~isempty(queue)
        v = queue(1); queue(1) = [];
        for w = adj{v}
            if depth(w) < 0
                depth(w) = depth(v) + 1;
                queue(end+1) = w; %#ok<AGROW>
            end
        end
    end
end

% UPR keys: deepest incident MODEL node
keys = zeros(1, numel(sys.uprs));
for k = 1:numel(sys.uprs)
    nodes = [sys.uprs(k).s, sys.uprs(k).t];
    nodes = nodes(nodes <= nModels);
    keys(k) = max(depth(nodes));
end
[~, order] = sortrows([-keys(:), (1:numel(keys))']);
order = order(:)';
end
