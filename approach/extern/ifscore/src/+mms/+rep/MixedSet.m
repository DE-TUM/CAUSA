classdef MixedSet
% MIXEDSET - mixed block space R^{p_c} x B^{p_b} (Sec. 4.1, App. F.1):
% continuous CZ block and Boolean LZ block kept separate at the model level
% (design rule 1). Either block may have dimension 0.

    properties (SetAccess = immutable)
        continuous  % mms.rep.CZ or []
        boolean     % mms.rep.LZ or []  (GF(2) discrete block, legacy name)
        discrete    % mms.rep.DZ or []  (general finite-field block, Gate 10.3)
    end
    properties (Dependent)
        pc
        pb
        pd
    end

    methods
        function obj = MixedSet(cz, lz, dz)
            narginchk(1, 3);
            if nargin < 2, lz = []; end
            if nargin < 3, dz = []; end
            if ~isempty(cz) && ~isa(cz, 'mms.rep.CZ')
                error('mms:dimension_mismatch', ...
                    'continuous block must be a mms.rep.CZ or [].');
            end
            if ~isempty(lz) && ~isa(lz, 'mms.rep.LZ')
                error('mms:dimension_mismatch', ...
                    'boolean block must be a mms.rep.LZ or [].');
            end
            if ~isempty(dz) && ~isa(dz, 'mms.rep.DZ')
                error('mms:dimension_mismatch', ...
                    'discrete block must be a mms.rep.DZ or [].');
            end
            obj.continuous = cz;
            obj.boolean = lz;
            obj.discrete = dz;
        end

        function v = get.pc(obj)
            if isempty(obj.continuous), v = 0; else, v = obj.continuous.n; end
        end
        function v = get.pb(obj)
            if isempty(obj.boolean), v = 0; else, v = obj.boolean.n; end
        end
        function v = get.pd(obj)
            if isempty(obj.discrete), v = 0; else, v = obj.discrete.n; end
        end

        function tf = isEmptyRep(obj)
            tf = (~isempty(obj.continuous) && isEmptyRep(obj.continuous)) ...
              || (~isempty(obj.boolean) && isEmptyRep(obj.boolean)) ...
              || (~isempty(obj.discrete) && isEmptyRep(obj.discrete));
        end
    end
end
