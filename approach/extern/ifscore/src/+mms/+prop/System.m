classdef System
% SYSTEM - uncertain multi-model system container (Def. 9): models with
% initial uncertainty sets (within-model constraints carried as initial
% A*xi = b inside the CZ, App. A) and UPRs.
%
% Assembly-time validation:
%  - (B4): for piecewise maps on DISTINCT edges sharing a source model,
%    the unions of branch guard coordinates must be disjoint
%    (mms:guard_overlap); declared via branches(.).coords.

    properties (SetAccess = immutable)
        models struct  % fields: .name, .init (MixedSet | SetUnion)
        uprs           % mms.prop.UPR array
        label char = ''  % optional annotation (Phase 4(a) amendment)
    end

    methods
        function obj = System(models, uprs, label)
            if ~isstruct(models) || ~all(isfield(models, {'name', 'init'}))
                error('mms:dimension_mismatch', ...
                    'models must be a struct array with name/init.');
            end
            for i = 1:numel(models)
                S = models(i).init;
                if ~(isa(S, 'mms.rep.MixedSet') || isa(S, 'mms.rep.SetUnion'))
                    error('mms:dimension_mismatch', ...
                        'model %d init must be a MixedSet or SetUnion.', i);
                end
            end
            if ~isa(uprs, 'mms.prop.UPR')
                error('mms:dimension_mismatch', 'uprs must be UPR objects.');
            end
            n = numel(models);
            for k = 1:numel(uprs)
                if any([uprs(k).s, uprs(k).t] > n)
                    error('mms:dimension_mismatch', ...
                        'UPR %d references a model out of range.', k);
                end
            end
            % field uniformity (Gate 10.3): one discrete field per system.
            % All DiscreteRelation edges (BoolRelation is the GF(2) case)
            % must share a field order; mixing e.g. GF(2) and GF(3)
            % relation sets is rejected.
            forder = [];
            for k = 1:numel(uprs)
                sg = uprs(k).sigma;
                if isa(sg, 'mms.prop.DiscreteRelation')
                    o = sg.field.order();
                    if isempty(forder)
                        forder = o;
                    elseif o ~= forder
                        error('mms:field_mismatch', ...
                            ['a system may use only one discrete field; ' ...
                             'found orders %d and %d.'], forder, o);
                    end
                end
            end
            % (B4) declared-coordinate disjointness across distinct edges
            % sharing a source model
            for k1 = 1:numel(uprs)
                for k2 = k1+1:numel(uprs)
                    s1 = uprs(k1).sigma; s2 = uprs(k2).sigma;
                    if ~isa(s1, 'mms.prop.PiecewiseMap') ...
                            || ~isa(s2, 'mms.prop.PiecewiseMap')
                        continue;
                    end
                    if isempty(intersect(uprs(k1).s, uprs(k2).s))
                        continue;               % different source variables
                    end
                    if ~isempty(intersect(allCoords(s1), allCoords(s2)))
                        error('mms:guard_overlap', ...
                            ['(B4) violated: piecewise UPRs %d and %d share ' ...
                             'guard coordinates on a common source model.'], ...
                            k1, k2);
                    end
                end
            end
            obj.models = models(:)';
            obj.uprs = uprs(:)';
            if nargin >= 3
                obj.label = char(label);
            end
        end
    end
end
