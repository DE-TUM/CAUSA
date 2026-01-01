function [tf, status] = evaluate_rule(pred, G_row, mag)
% EVALUATE_RULE  Recursively evaluate a composable scoping predicate.
%
% tf = evaluate_rule(pred, G_row)
%
% pred  : predicate struct produced by uncertainty_free / norm_threshold /
%         conjunction / disjunction / negation.
% G_row : (optional) generator row vector describing the uncertainty that
%         the proposed propagation would inject into the target element.
%         Pass [] when no propagation is being evaluated.
%
% Returns true iff the predicate is SATISFIED by the proposed propagation.
% A satisfied predicate means propagation is permitted; a violated
% predicate means it must be blocked.
%
% Conservative-evaluation rule:
%   When G_row is empty (the caller is performing a pre-step gate check
%   with no magnitude information), primitive predicates that depend on
%   G_row evaluate to FALSE (block). This matches the legacy behaviour of
%   check_allowed under S.E_free: any propagation into a protected element
%   is rejected unless the caller can prove the rule holds.

    if nargin < 2
        G_row = [];
    end
    if nargin < 3
        mag = [];       % [] => decide from G_row, exactly as before
    end
    if ~isstruct(pred) || ~isfield(pred, 'type')
        error('evaluate_rule:badPredicate', ...
            'Expected a predicate struct with a .type field.');
    end

    % MAG, when supplied, is the LP-exact half-width of the target row of the
    % compound forward image (see scope_magnitude). It replaces G_row as the
    % quantity the magnitude primitives test -- the SAME predicate, asked about
    % what actually arrives rather than about the whole transformed block. The
    % conservative-empty convention below is unchanged: an absent magnitude
    % still blocks.
    % P2 / item 4. An UNDEFINED magnitude must not fall through to the G_row
    % branch. It used to: `use_mag` excluded NaN, and evaluation then tested
    % norm(G_row) instead -- silently answering a question about the exact
    % arriving magnitude with the constraint-blind naive one, and able to
    % return SATISFIED on a value that does not exist. An unavailable
    % magnitude is now conclusive: the predicate is undefined, and the
    % conservative branch (block) is taken, flagged through STATUS so a
    % caller can separate "violated" from "not determinable".
    status = 'ok';
    mag_supplied = ~isempty(mag) && isnumeric(mag) && isscalar(mag);
    if mag_supplied && isnan(mag)
        tf = false;
        status = 'undefined_magnitude';
        return;
    end
    use_mag = mag_supplied && ~isnan(mag);

    switch pred.type
        case 'uncertainty_free'
            if use_mag
                tf = (mag == 0);
            else
                % Satisfied only if a G_row is provided AND it is all-zero.
                tf = ~isempty(G_row) && all(G_row(:) == 0);
            end

        case 'norm_threshold'
            if use_mag
                tf = (mag <= pred.epsilon);
            else
                % Satisfied only if a G_row is provided AND norm <= epsilon.
                tf = ~isempty(G_row) && norm(G_row) <= pred.epsilon;
            end

        case 'conjunction'
            % OD2: undefined if ANY operand is undefined; an undefined rule
            % never holds. (All operands share one magnitude, so today the
            % early return above decides; this keeps it right if they ever
            % do not.)
            tf = true;
            for i = 1:numel(pred.children)
                [ci, cs] = evaluate_rule(pred.children{i}, G_row, mag);
                if ~strcmp(cs, 'ok'), status = cs; end
                tf = tf && ci;
            end
            if ~strcmp(status, 'ok'), tf = false; end

        case 'disjunction'
            % OD2: undefined if ANY operand is undefined (not Kleene).
            tf = false;
            for i = 1:numel(pred.children)
                [ci, cs] = evaluate_rule(pred.children{i}, G_row, mag);
                if ~strcmp(cs, 'ok'), status = cs; end
                tf = tf || ci;
            end
            if ~strcmp(status, 'ok'), tf = false; end

        case 'negation'
            [ci, cs] = evaluate_rule(pred.child, G_row, mag);
            if ~strcmp(cs, 'ok')
                tf = false; status = cs;         % OD2: undefined never holds
            else
                tf = ~ci;
            end

        otherwise
            error('evaluate_rule:unknownType', ...
                'Unknown predicate type: %s', pred.type);
    end
end
