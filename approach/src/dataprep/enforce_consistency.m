function [result, varargout] = enforce_consistency(models, mode, varargin)
% ENFORCE_CONSISTENCY Apply intersection for consistency enforcement (restriction)
%
% PAPER SEMANTICS: "Consistency under uncertainty" step
% This applies intersection (and_) to restrict model sets AFTER they
% have been built via stacking. This is the ONLY place where intersection
% is used for consistency enforcement in the framework.
%
% SYNTAX:
%   models_safe = enforce_consistency(models, 'within_model', constraint_fn)
%   Z_MMR = enforce_consistency(models, 'mmr')
%   [Z_MMR, models_updated] = enforce_consistency(models, 'mmr')
%
% INPUTS:
%   models - Output from model_aggregation (stacked generators)
%   mode   - Consistency enforcement mode:
%            'within_model' - Intersect each model with constraint sets
%            'mmr'          - Compute MMR = ⋂_{M_l} Z_{M_l} (all models)
%   
%   For 'within_model' mode:
%       constraint_fn - Function handle @(k) returning constraint set for model k
%                       or [] for no constraint. Example: @(k) admissible_regions{k}
%   
%   For 'mmr' mode: no additional arguments needed
%
% OUTPUTS:
%   For 'within_model': models_safe with restricted sets
%   For 'mmr': Z_MMR (intersection of all models)
%              Optional second output: models updated with Z_MMR
%
% EXAMPLES:
%   % Example 1: Per-model constraints
%   admissible = conPolyZono(...);  % Some constraint set
%   constraint_fn = @(k) (k==1) ? admissible : [];
%   models_safe = enforce_consistency(models, 'within_model', constraint_fn);
%
%   % Example 2: MMR computation (multi-model consistency)
%   Z_MMR = enforce_consistency(models, 'mmr');
%   % Z_MMR is the intersection of all model sets
%
%   % Example 3: MMR with model update
%   [Z_MMR, models_updated] = enforce_consistency(models, 'mmr');
%   % All models_updated(k).Z now equal Z_MMR
%
% NOTES:
%   - Empty set detection is performed (warns if inconsistent)
%   - This is where and_() is legitimately used for consistency
%   - MMR mode computes the consistent region across all models
%
% SEE ALSO: model_aggregation, stack_independent_cPZ

    switch lower(mode)
        case 'within_model'
            % Intersect each model with per-model constraint sets
            assert(nargin >= 3, 'within_model mode requires constraint_fn argument');
            constraint_fn = varargin{1};
            result = apply_within_model_constraints(models, constraint_fn);
            
        case 'mmr'
            % Compute MMR = ⋂_{M_l} Z_{M_l} (intersection of all models)
            if nargout <= 1
                result = compute_mmr(models);
            else
                [result, models_updated] = compute_mmr(models);
                varargout{1} = models_updated;
            end
            
        otherwise
            error('Unknown mode "%s". Use ''within_model'' or ''mmr''.', mode);
    end
end

function models_consistent = apply_within_model_constraints(models, constraint_fn)
    % Apply per-model constraint sets via intersection
    models_consistent = models;
    
    for k = 1:numel(models)
        constraint_set = constraint_fn(k);
        
        % Check if constraint exists (skip if empty numeric array [])
        if ~(isnumeric(constraint_set) && isempty(constraint_set))
            % Apply intersection for consistency (restriction operation)
            Z_safe = and_(models(k).Z, constraint_set);
            
            % Check for empty set (consistency violation)
            if representsa(Z_safe, 'emptySet')
                warning('enforce_consistency: Model "%s" became empty after constraint intersection. Inconsistent constraints.', ...
                    models(k).name);
            end
            
            models_consistent(k).Z = Z_safe;
        end
    end
end

function [Z_MMR, varargout] = compute_mmr(models)
    % Compute MMR = ⋂_{M_l} Z_{M_l} (multi-model consistency)
    assert(numel(models) >= 1, 'Need at least one model for MMR computation');
    
    % Start with first model
    Z_MMR = models(1).Z;
    
    % Iteratively intersect with remaining models
    for k = 2:numel(models)
        Z_MMR = and_(Z_MMR, models(k).Z);
        
        % Check for empty set (inconsistent models)
        if representsa(Z_MMR, 'emptySet')
            warning(['enforce_consistency (MMR): Intersection became empty after model "%s".\n' ...
                     'Models are mutually inconsistent.'], models(k).name);
            break;
        end
    end
    
    % Optional: update all models with MMR
    if nargout >= 2
        models_updated = models;
        for k = 1:numel(models)
            models_updated(k).Z = Z_MMR;
        end
        varargout{1} = models_updated;
    end
end
