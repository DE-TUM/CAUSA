function tf = isForest(sys)
% ISFOREST - (B1) check: is the underlying UNDIRECTED graph of the system a
% forest? Wide edges are expanded via their auxiliary product node
% (Remark 1, App. F.6), so a wide edge is a star, not a clique.

[edges, nNodes] = mms.graph.expandedEdges(sys);
parent = 1:nNodes;
tf = true;
for e = 1:size(edges, 1)
    ru = findRoot(edges(e, 1));
    rv = findRoot(edges(e, 2));
    if ru == rv
        tf = false;              % cycle (includes parallel edges)
        return;
    end
    parent(ru) = rv;
end

    function r = findRoot(x)
        while parent(x) ~= x
            parent(x) = parent(parent(x));
            x = parent(x);
        end
        r = x;
    end
end
