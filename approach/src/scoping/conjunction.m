function p = conjunction(varargin)
% CONJUNCTION  Predicate combinator: AND of two or more sub-predicates.
%
% Usage:
%   p = conjunction(p1, p2, ...)
%
% Semantics: satisfied iff EVERY child predicate is satisfied.
% Short-circuits at the first false child during evaluation.

    if nargin < 2
        error('conjunction:tooFewArgs', ...
            'conjunction requires at least two child predicates.');
    end
    children = varargin;
    for i = 1:numel(children)
        if ~isstruct(children{i}) || ~isfield(children{i}, 'type')
            error('conjunction:badChild', ...
                'Child %d is not a predicate struct (missing .type).', i);
        end
    end
    p = struct();
    p.type     = 'conjunction';
    p.children = children;
end
