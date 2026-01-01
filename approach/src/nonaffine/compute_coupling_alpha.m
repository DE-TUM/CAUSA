function [alpha, info] = compute_coupling_alpha(rel, c_global, symbols, src_idx, ~)
%COMPUTE_COUPLING_ALPHA  Linearised coupling coefficient d(target)/d(source)
%   evaluated at the scenario centres.
%
%   Strategy (tried in order):
%     1. Numerical Jacobian via eval — most general, handles additive,
%        multiplicative, power, compound expressions.
%     2. Leading regression coefficient when the source is absent.
%     3. Otherwise the coefficient is UNDEFINED: alpha = NaN, info.method =
%        'undefined', info.reason says why. Never a substitute value. (Until
%        2026-09-30 this step returned 1.0 as 'fallback_unit', which is how the
%        10 structural v2 relations propagated with 1.0 instead of their
%        declared coefficients: eval_fix/STRUCTURAL_COEFFS.md.)
%
%   Physical constants (g, pi) and all scenario symbols are resolved from
%   their cited values. A name that is NOT a scenario element or known
%   constant makes the expression undefined: the parser raises
%   mmscore:expr:unknownName, try_eval_jacobian returns NaN without evaluating
%   anything, and strategy 1 is skipped. (Until 2026-09-30 such names were
%   set to 1.0 and a nominal Jacobian was returned.)
%
%   INFO fields:
%     .method      — 'jacobian' | 'leading_coeff' | 'undefined'
%     .unresolved  — RHS tokens that made the Jacobian undefined (empty = clean)
%     .is_nominal  — false for every defined coefficient (unknown names now make
%                    the Jacobian undefined instead of nominal)
%     .reason      — why the coefficient is undefined ('' when defined)
%
%   Standalone (shared by run_mms_scenario dispatch and the forest builder's
%   relation_affine_certificate — single source of truth).

    alpha = NaN;
    info = struct('method', 'undefined', 'unresolved', {{}}, 'is_nominal', false, ...
                  'reason', '');

    if ~isfield(rel, 'expression') || isempty(rel.expression)
        info.reason = 'no expression';
        return;
    end

    src_sym = rel.source_symbol;

    % Strategy 1: numerical Jacobian via eval
    [alpha_eval, unresolved] = try_eval_jacobian(rel.expression, symbols, c_global, src_idx, src_sym);
    if ~isnan(alpha_eval)
        % OD2b B6: a computed slope is the coefficient whenever the source
        % APPEARS in the equation -- including exactly 0 (e.g. DeltaIoT
        % m12->m3, max attained by h). A computed zero is a valid value, not
        % an unknown; until B6 it fell through to the leading-coefficient
        % heuristic, and on the final-chain code to a unit placeholder.
        if abs(alpha_eval) > 1e-15 || source_in_expression(rel.expression, src_sym)
            alpha = alpha_eval;
            info.method = 'jacobian';
            info.unresolved = unresolved;
            % Nominal if any token multiplying/dividing the source was faked.
            info.is_nominal = ~isempty(unresolved);
            if alpha_eval == 0, info.reason = 'zero at the operating point'; end
            return;
        end
        % the source does not appear in the equation -- try Strategy 2
    end

    % Strategy 2: source absent from expression — extract leading coefficient
    %   Handles DeltaIoT-style regressions: target = 0.38 * 15 + (-2.13)
    %   The coefficient IS the coupling (target sensitivity to interference).
    alpha_lead = try_leading_coefficient(rel.expression);
    if ~isnan(alpha_lead)
        od2b_census('placeholder:leading_coeff', '%s: %s', src_sym, rel.expression);   % OD2b B6
        alpha = alpha_lead;
        info.method = 'leading_coeff';
        info.unresolved = {};
        info.is_nominal = false;
        return;
    end

    % Strategy 3: none. The coefficient is undefined; say why.
    od2b_census('placeholder:undefined', '%s: %s', src_sym, rel.expression);   % OD2b B6
    info.unresolved = unresolved;
    if ~isempty(unresolved)
        info.reason = sprintf('unknown name(s) in expression: %s', strjoin(unresolved, ','));
    elseif isnan(alpha_eval)
        info.reason = 'expression not evaluatable as target = f(source)';
    else
        info.reason = sprintf(['d(target)/d(%s) is 0 at the centre (source absent from ' ...
                               'the expression?) and no leading coefficient'], src_sym);
    end
end

function tf = source_in_expression(expr, src_sym)
%SOURCE_IN_EXPRESSION  Does the source symbol occur in the equation's RHS? (OD2b B6)
    tf = false;
    rhs = extract_rhs(expr);
    if isempty(rhs) || isempty(src_sym), return; end
    tf = ~isempty(regexp(rhs, ['(?<![A-Za-z0-9_])' regexptranslate('escape', src_sym) '(?![A-Za-z0-9_])'], 'once'));
end
