function [edges, nNodes, auxOf] = expandedEdges(sys)
% EXPANDEDEDGES - undirected edge list of the system graph with wide UPRs
% expanded through auxiliary product nodes (Remark 1): nodes 1..n are
% models; each wide UPR k gets one aux node; auxOf(k) is its id (0 for
% narrow UPRs, whose single edge is (s, t)).

n = numel(sys.models);
edges = zeros(0, 2);
auxOf = zeros(1, numel(sys.uprs));
nNodes = n;
for k = 1:numel(sys.uprs)
    u = sys.uprs(k);
    if isWide(u)
        nNodes = nNodes + 1;
        auxOf(k) = nNodes;
        for j = 1:numel(u.s)
            edges(end+1, :) = [u.s(j), auxOf(k)]; %#ok<AGROW>
        end
        edges(end+1, :) = [auxOf(k), u.t]; %#ok<AGROW>
    else
        edges(end+1, :) = [u.s, u.t]; %#ok<AGROW>
    end
end
end
