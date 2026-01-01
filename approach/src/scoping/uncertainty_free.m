function p = uncertainty_free(element)
% UNCERTAINTY_FREE  Predicate: target element must stay at its nominal value.
%
% Usage:
%   p = uncertainty_free()           % element bound implicitly by S.rules.(name)
%   p = uncertainty_free('T_motor')  % element bound explicitly (informational)
%
% Semantics (when evaluated against a proposed propagation row G_row):
%   The predicate is SATISFIED iff no uncertainty is being introduced,
%   i.e. G_row is empty, all-zero or absent.
%
% This is a primitive predicate consumed by evaluate_rule and composed
% with conjunction / disjunction / negation.

    p = struct();
    p.type = 'uncertainty_free';
    if nargin >= 1 && ~isempty(element)
        p.element = element;
    else
        p.element = '';
    end
end
