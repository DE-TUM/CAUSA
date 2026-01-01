function p = negation(child)
% NEGATION  Predicate combinator: logical NOT of a sub-predicate.
%
% Usage:
%   p = negation(child)
%
% Semantics: satisfied iff `child` is NOT satisfied.

    if nargin < 1 || ~isstruct(child) || ~isfield(child, 'type')
        error('negation:badChild', ...
            'negation requires one child predicate struct (with .type).');
    end
    p = struct();
    p.type  = 'negation';
    p.child = child;
end
