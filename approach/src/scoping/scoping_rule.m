function S = scoping_rule(E_free, epsilon, rules)
% SCOPING_RULE  Constructor for a scoping rule S = (E_free, epsilon, rules).
%
% E_free  : cell array of dimension name strings declared uncertainty-free.
%           Propagation into any dimension in E_free is unconditionally
%           blocked (old semantics, preserved for backward compatibility).
% epsilon : optional scalar norm threshold (default Inf = disabled).
%           When finite, propagation is also blocked if norm(G_row) > epsilon.
% rules   : optional struct mapping target-element name -> composable
%           predicate built with uncertainty_free / norm_threshold /
%           conjunction / disjunction / negation.
%
%           Example:
%             rules.T_motor_max = disjunction( ...
%                 norm_threshold(0.05), ...
%                 uncertainty_free());
%             S = scoping_rule({}, Inf, rules);
%
%           When a per-element predicate is present it OVERRIDES the
%           old E_free / epsilon gate for that element. Elements with
%           no entry in `rules` still fall back to the old gate.

    if nargin < 1 || isempty(E_free)
        S.E_free = {};
    else
        S.E_free = E_free;
    end
    if nargin < 2 || isempty(epsilon)
        S.epsilon = Inf;
    else
        S.epsilon = epsilon;
    end
    if nargin < 3 || isempty(rules)
        S.rules = struct();
    else
        if ~isstruct(rules)
            error('scoping_rule:badRules', ...
                '`rules` must be a struct mapping element name -> predicate.');
        end
        S.rules = rules;
    end

    % Repair is opt-in: blocking is the default enforcement. When true,
    % a blocked edge triggers simple_repair (shrink attributed sources)
    % before falling back to a hard block.
    S.repair_enabled = false;

    % Which magnitude drives the VERDICT. false (default) keeps the legacy
    % norm(G_row), so every existing run is bit-identical. true switches the
    % gate to the LP-exact half-width of the target row of the compound
    % forward image under A xi = b -- what actually arrives, rather than the
    % 2-norm of the whole [source, target] block. Both readings are recorded
    % on every edge either way (see scope_magnitude, GATE_LP_GAP.md).
    S.exact_magnitude = false;
end
