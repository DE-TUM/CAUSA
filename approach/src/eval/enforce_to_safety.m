function S = enforce_to_safety(certified_parts)
%ENFORCE_TO_SAFETY  Build a scoping rule that makes all certified parts uncertainty-free.
%
%   S = enforce_to_safety(certified_parts)
%
%   Returns a scoping rule struct where every certified part has an
%   uncertainty_free predicate. This is the shared safety target that all
%   three methods must reach. The methods differ only in HOW they reach it
%   (and how much freedom they sacrifice).
%
%   This function exists so the safety target is defined in exactly one place.
%   All three methods call it. The assert_same_safety guard verifies they all
%   achieved the same outcome.
%
%   INPUT
%     certified_parts : cell array of strings — dimension names to protect
%
%   OUTPUT
%     S : scoping rule struct (from scoping_rule.m) with uncertainty_free
%         predicates for every certified part

    rules = struct();
    for i = 1:numel(certified_parts)
        part = certified_parts{i};
        rules.(part) = uncertainty_free();
    end
    S = scoping_rule({}, Inf, rules);
end
