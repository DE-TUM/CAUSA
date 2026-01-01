function p = source_specific(varargin)
% SOURCE_SPECIFIC  Bind predicates to selected source -> target propagations.
%
% Usage:
%   rules.target = source_specific( ...
%       'source_a', norm_threshold(0.05), ...
%       'source_b', uncertainty_free());
%
% The target is supplied by the field name in S.rules. If the current
% source has no entry, check_allowed falls back to E_free / S.epsilon.

    if nargin < 2 || mod(nargin, 2) ~= 0
        error('source_specific:badArgs', ...
            'Expected one or more source-name / predicate pairs.');
    end

    entries = struct('source', {}, 'predicate', {});
    for i = 1:2:nargin
        source = varargin{i};
        pred = varargin{i + 1};

        if isstring(source) && isscalar(source)
            source = char(source);
        end
        if ~ischar(source) || isempty(source)
            error('source_specific:badSource', ...
                'Each source name must be a nonempty character vector or string scalar.');
        end
        if ~isstruct(pred) || ~isfield(pred, 'type') ...
                || strcmp(pred.type, 'source_specific')
            error('source_specific:badPredicate', ...
                'Each source must be followed by a composable scoping predicate.');
        end
        if any(strcmp({entries.source}, source))
            error('source_specific:duplicateSource', ...
                'Source "%s" is specified more than once.', source);
        end

        entries(end + 1).source = source; %#ok<AGROW>
        entries(end).predicate = pred;
    end

    p = struct('type', 'source_specific', 'entries', entries);
end
