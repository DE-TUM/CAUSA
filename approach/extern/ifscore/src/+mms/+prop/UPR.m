classdef UPR
% UPR - Uncertainty Propagation Rule (Def. 8): tuple (s, t, sigma). A wide
% edge (additive fan-in, App. F.6, design rule 5) has a vector s and a
% sigma acting on the stacked product source space - never two edges.

    properties (SetAccess = immutable)
        s      double  % source model index, or index row for a wide edge
        t      double  % target model index
        sigma          % mms.prop.Relation | mms.prop.DiscreteRelation | mms.prop.BlockRelation | mms.prop.PiecewiseMap
    end

    methods
        function obj = UPR(s, t, sigma)
            if ~(isnumeric(s) && isrow(s) && ~isempty(s) ...
                    && all(mod(s, 1) == 0) && all(s >= 1))
                error('mms:dimension_mismatch', ...
                    's must be a positive index or index row.');
            end
            if ~(isnumeric(t) && isscalar(t) && mod(t, 1) == 0 && t >= 1)
                error('mms:dimension_mismatch', 't must be a positive index.');
            end
            if ~(isa(sigma, 'mms.prop.Relation') ...
                    || isa(sigma, 'mms.prop.DiscreteRelation') ...
                    || isa(sigma, 'mms.prop.BlockRelation') ...
                    || isa(sigma, 'mms.prop.PiecewiseMap'))
                error('mms:dimension_mismatch', ...
                    'sigma must be a Relation, DiscreteRelation, BlockRelation, or PiecewiseMap (the functional AffineMap is retired).');
            end
            if isa(sigma, 'mms.prop.Relation')
                % hyperedge (N_ARY_DESIGN.md, Berge): endpoint order is
                % [s..., t] and the relation's arity must match exactly -
                % k = numel(s) + 1 (fromWideAffine block order: sources
                % first, target LAST). Binary edges are the k = 2 case.
                if sigma.k ~= numel(s) + 1
                    error('mms:dimension_mismatch', ...
                        'relation arity k=%d must equal numel(s)+1=%d (endpoints [s..., t]).', ...
                        sigma.k, numel(s) + 1);
                end
            elseif isa(sigma, 'mms.prop.BlockRelation')
                % block-diagonal pair: same hyperedge contract (both blocks
                % share the endpoints, so one arity pin covers them).
                if sigma.k ~= numel(s) + 1
                    error('mms:dimension_mismatch', ...
                        'relation arity k=%d must equal numel(s)+1=%d (endpoints [s..., t]).', ...
                        sigma.k, numel(s) + 1);
                end
            elseif isa(sigma, 'mms.prop.DiscreteRelation')
                % same hyperedge contract as the continuous Relation
                % (Gate R3 GF(2)/field stacking): k = numel(s) + 1.
                if sigma.k ~= numel(s) + 1
                    error('mms:dimension_mismatch', ...
                        'relation arity k=%d must equal numel(s)+1=%d (endpoints [s..., t]).', ...
                        sigma.k, numel(s) + 1);
                end
            end
            if any(s == t) || numel(unique(s)) ~= numel(s)
                % a repeated endpoint is a multi-edge in the bipartite
                % incidence graph - a cycle by definition (Berge).
                error('mms:not_berge_acyclic', ...
                    ['self-loop / repeated-endpoint UPRs are excluded by (B1): ' ...
                     'a repeated endpoint is an incidence multi-edge (cycle). ' ...
                     'Carry within-model relations as initial A*xi = b.']);
            end
            obj.s = double(s); obj.t = double(t); obj.sigma = sigma;
        end

        function tf = isWide(obj)
            tf = numel(obj.s) > 1;
        end
    end
end
