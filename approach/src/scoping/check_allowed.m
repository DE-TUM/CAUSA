function [allowed, mag, status] = check_allowed(target_dim, S, G_row, source_id, ctx)
% CHECK_ALLOWED  Gate function: returns true if uncertainty may propagate
%                into target_dim.
%
% target_dim : string -- name of the target dimension
% S          : scoping rule struct (see scoping_rule.m). May carry an
%              optional field `S.rules` mapping element name -> composable
%              predicate (uncertainty_free / norm_threshold / conjunction /
%              disjunction / negation).
% G_row      : optional generator row vector for norm-threshold / predicate
%              evaluation.
% source_id  : optional source element name. Used only when the target rule
%              was built with source_specific().
%
% Precedence:
%   1. If S has a composed predicate for target_dim, evaluate it. For a
%      source_specific predicate, this applies only when source_id matches.
%   2. Otherwise apply the old rule:
%        - false if target_dim is listed in S.E_free, OR
%        - false if G_row is provided and norm(G_row) > S.epsilon.
%      true otherwise.

    if nargin < 3
        G_row = [];
    end
    if nargin < 4
        source_id = '';
    end
    if nargin < 5
        ctx = [];
    end

    % 0. The magnitude, both readings, ALWAYS computed -- the caller records it
    %    on every edge, admitted or blocked, not only where block_reason runs.
    %    See scope_magnitude and SEMANTICS.md §7.
    mag = scope_magnitude(G_row, ctx);
    status = 'ok';     % OD2: 'ok' | 'undefined_magnitude' | 'malformed'

    % OD2 B3: a source_specific rule that names a non-root is MALFORMED, so
    % every check on its target is undefined -- never a fall-through to
    % allowed = true because no entry matches this edge's source.
    if isstruct(S) && isfield(S, 'rules') && isstruct(S.rules) && ischar(target_dim) ...
            && isfield(S.rules, target_dim) && isstruct(S.rules.(target_dim)) ...
            && isfield(S.rules.(target_dim), 'malformed') && S.rules.(target_dim).malformed
        allowed = false; status = 'malformed';
        return;
    end
    % OD2 A1: an exact magnitude that was asked for but is undefined (NaN) is
    % an undefined reading. It must not fall back to the naive norm.
    want_exact = isstruct(S) && isfield(S, 'exact_magnitude') ...
                 && ~isempty(S.exact_magnitude) && S.exact_magnitude;
    if want_exact && isnan(mag.exact)
        allowed = false; status = 'undefined_magnitude';
        return;
    end

    % Which reading drives the VERDICT. Default is the legacy naive norm, so
    % this change is inert for every existing run; S.exact_magnitude = true
    % switches the gate to the LP-exact arriving quantity.
    use_exact = isstruct(S) && isfield(S, 'exact_magnitude') ...
                && ~isempty(S.exact_magnitude) && S.exact_magnitude ...
                && ~isnan(mag.exact);
    if use_exact
        m = mag.exact;
    else
        m = [];                 % [] => evaluate_rule keeps its G_row behaviour
    end

    % 1. Composable predicate path (Task 1 extension).
    [pred, has_predicate] = resolve_scoping_predicate(target_dim, S, source_id);
    if has_predicate
        [allowed, status] = evaluate_rule(pred, G_row, m);
        if ~strcmp(status, 'ok'), allowed = false; end
        return;
    end

    % 2. Old version E_free / epsilon gate.
    if isfield(S, 'E_free') && ismember(target_dim, S.E_free)
        allowed = false;
        return;
    end
    if isfield(S, 'epsilon') && ~isempty(G_row)
        if use_exact
            gate_value = mag.exact;
        else
            gate_value = norm(G_row);
        end
        if gate_value > S.epsilon
            allowed = false;
            return;
        end
    end
    allowed = true;
end
