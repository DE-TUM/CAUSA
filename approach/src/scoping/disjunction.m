function p = disjunction(varargin)
% DISJUNCTION  Predicate combinator: OR of two or more sub-predicates.
%
% Usage:
%   p = disjunction(p1, p2, ...)
%
% Semantics: satisfied iff AT LEAST ONE child predicate is satisfied.
% Short-circuits at the first true child during evaluation.

    if nargin < 2
        error('disjunction:tooFewArgs', ...
            'disjunction requires at least two child predicates.');
    end
    children = varargin;
    for i = 1:numel(children)
        if ~isstruct(children{i}) || ~isfield(children{i}, 'type')
            error('disjunction:badChild', ...
                'Child %d is not a predicate struct (missing .type).', i);
        end
    end
    p = struct();
    p.type     = 'disjunction';
    p.children = children;
end
