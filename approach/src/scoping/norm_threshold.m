function p = norm_threshold(varargin)
% NORM_THRESHOLD  Predicate: uncertainty radius into target must be <= epsilon.
%
% Usage:
%   p = norm_threshold(epsilon)
%   p = norm_threshold(element, epsilon)
%
% Semantics (evaluated against a proposed propagation row G_row):
%   Satisfied iff isempty(G_row) || norm(G_row) <= epsilon.

    element = '';
    switch nargin
        case 1
            epsilon = varargin{1};
        case 2
            element = varargin{1};
            epsilon = varargin{2};
        otherwise
            error('norm_threshold:badArgs', ...
                'Usage: norm_threshold(epsilon) or norm_threshold(element, epsilon).');
    end

    if ~isnumeric(epsilon) || ~isscalar(epsilon) || ~isreal(epsilon) || epsilon < 0
        error('norm_threshold:badEpsilon', 'epsilon must be a nonnegative real scalar.');
    end

    p = struct();
    p.type    = 'norm_threshold';
    p.epsilon = epsilon;
    p.element = element;
end
