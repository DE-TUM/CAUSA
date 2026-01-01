classdef PiecewiseMap
% PIECEWISEMAP - piecewise-affine transfer (Table 3 guarded/constraint-based
% patterns, App. F.2): finitely many affine branches, each with a guard
% region over declared source coordinates. Branch fields:
%   .coords  row of source coordinate indices the guard constrains
%            (declared, not inferred - B4 disjointness is checked across
%            distinct edges at system assembly)
%   .guard   mms.rep.MixedSet over exactly those coordinates
%   .F .f    affine branch map (continuous); optional .Fb .fb (Boolean)

    properties (SetAccess = immutable)
        branches struct
    end

    methods
        function obj = PiecewiseMap(branches)
            if ~isstruct(branches) || isempty(branches) ...
                    || ~all(isfield(branches, {'coords', 'guard', 'F', 'f'}))
                error('mms:dimension_mismatch', ...
                    'branches must be a struct array with coords/guard/F/f.');
            end
            for i = 1:numel(branches)
                b = branches(i);
                if ~(isnumeric(b.coords) && isrow(b.coords) ...
                        && all(mod(b.coords, 1) == 0) && all(b.coords >= 1))
                    error('mms:dimension_mismatch', ...
                        'branch %d: coords must be a row of indices.', i);
                end
                if ~isa(b.guard, 'mms.rep.MixedSet')
                    error('mms:dimension_mismatch', ...
                        'branch %d: guard must be a MixedSet.', i);
                end
                if b.guard.pc ~= numel(b.coords)
                    error('mms:dimension_mismatch', ...
                        'branch %d: guard must live on exactly the coords.', i);
                end
            end
            obj.branches = branches(:)';
        end

        function c = allCoords(obj)
            c = unique([obj.branches.coords]);
        end
    end
end
