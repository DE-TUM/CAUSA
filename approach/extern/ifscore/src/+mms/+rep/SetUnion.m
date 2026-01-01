classdef SetUnion
% SETUNION - finite union of MixedSet over one block space (App. F.2,
% Corollary 2, design rule 6). Operations distribute branch-wise; the union
% of zero members is empty.

    properties (SetAccess = immutable)
        members  % 1 x k cell of mms.rep.MixedSet
    end
    properties (Dependent)
        nMembers
    end

    methods
        function obj = SetUnion(members)
            if ~iscell(members)
                error('mms:dimension_mismatch', 'members must be a cell array.');
            end
            members = reshape(members, 1, []);
            for i = 1:numel(members)
                if ~isa(members{i}, 'mms.rep.MixedSet')
                    error('mms:dimension_mismatch', ...
                        'every member must be a mms.rep.MixedSet.');
                end
            end
            if numel(members) > 1
                pcs = cellfun(@(m) m.pc, members);
                pbs = cellfun(@(m) m.pb, members);
                if any(pcs ~= pcs(1)) || any(pbs ~= pbs(1))
                    error('mms:dimension_mismatch', ...
                        'all members of a union must live in one block space.');
                end
            end
            obj.members = members;
        end

        function v = get.nMembers(obj)
            v = numel(obj.members);
        end

        function tf = isEmptyRep(obj)
            tf = obj.nMembers == 0 ...
                || all(cellfun(@isEmptyRep, obj.members));
        end
    end
end
