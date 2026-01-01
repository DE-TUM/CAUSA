function p = local_paths(what)
% LOCAL_PATHS (TEMPLATE) - per-machine absolute paths, never tracked
% (design rule 8). Copy this file to tools/local_paths.m (gitignored) and
% fill in the placeholders; environment variables take precedence.
%
%   p = local_paths('generator')     root of the synthetic MMS generator
%                                    (env override: MMS_GENERATOR_PATH)
%   p = local_paths('oldframework')  root of the legacy evaluation
%                                    framework, READ-ONLY reference
%                                    (env override: MMS_OLDFRAMEWORK_PATH)

switch what
    case 'generator'
        p = resolve('MMS_GENERATOR_PATH', '<GENERATOR_PATH>');
    case 'oldframework'
        p = resolve('MMS_OLDFRAMEWORK_PATH', '<OLDFRAMEWORK_PATH>');
    otherwise
        error('mms:local_paths', 'unknown path key "%s".', what);
end
end

function p = resolve(envVar, placeholder)
p = getenv(envVar);
if isempty(p)
    p = placeholder;   % fill in tools/local_paths.m
end
if startsWith(p, '<')
    error('mms:local_paths', ...
        ['path not configured: set %s or create tools/local_paths.m ' ...
         'from the template.'], envVar);
end
end
