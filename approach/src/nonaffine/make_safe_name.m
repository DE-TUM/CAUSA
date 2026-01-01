function safe = make_safe_name(name)
%MAKE_SAFE_NAME  Convert a symbol name to a valid MATLAB variable name.
%   Handles: names starting with digits, names that are MATLAB keywords,
%   names containing invalid characters.
%
%   Standalone (shared by run_mms_scenario dispatch and the forest builder's
%   relation_affine_certificate — single source of truth for the coupling
%   coefficient / linearization-remainder machinery).
    safe = regexprep(name, '[^a-zA-Z0-9_]', '_');
    if isempty(safe) || ~isletter(safe(1))
        safe = ['v_' safe];
    end
    % Avoid shadowing 'pi' — use 'pi_' for the constant
    if strcmp(safe, 'pi')
        safe = 'pi_val';
    end
    % Avoid conflict with MATLAB keywords
    if iskeyword(safe)
        safe = [safe '_v'];
    end
end
