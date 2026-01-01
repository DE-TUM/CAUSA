function s = describe_nominal_alpha(info)
%DESCRIBE_NOMINAL_ALPHA  Human-readable reason a coefficient is only nominal.
%
%   NON-AFFINE MODULE. Only meaningful for the linearised coupling coefficient
%   of a non-affine parametric/structural relation; the core affine path never
%   produces a nominal coefficient. See nonaffine/README.md.
    if strcmp(info.method, 'fallback_unit')
        s = 'expression not parseable as target = f(source)';
    elseif ~isempty(info.unresolved)
        s = sprintf('unmodeled parameter(s) treated as 1.0: %s', ...
            strjoin(info.unresolved, ', '));
    else
        s = 'nominal';
    end
end
