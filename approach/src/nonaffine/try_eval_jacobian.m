function [alpha, unresolved] = try_eval_jacobian(expr, symbols, c_global, src_idx, src_sym)
%TRY_EVAL_JACOBIAN  Numerical Jacobian via expression evaluation.
%
%   Parses the RHS of 'target = f(source, params)', substitutes all known
%   symbol centres and physical constants, then computes
%       alpha = (f(c_src + delta) - f(c_src - delta)) / (2*delta)
%
%   UNRESOLVED returns the RHS tokens that are neither scenario symbols nor
%   known constants (e.g. arm lengths, tank capacities, efficiencies). A
%   non-empty list means the relation is UNDEFINED here: the parser raised
%   mmscore:expr:unknownName, nothing was evaluated, and ALPHA is NaN. (Until
%   2026-09-30 such tokens were set to 1.0 and a nominal alpha was returned.)
%
%   Standalone (shared by run_mms_scenario and relation_affine_certificate).

    alpha = NaN;
    unresolved = {};

    try
        prep = prepare_expr_eval(expr, symbols, c_global);
    catch ME
        % Only an unknown name is converted (unknown_names rethrows anything
        % else). Undefined: alpha stays NaN, no substitute is evaluated.
        unresolved = unknown_names(ME);
        return;
    end
    if ~prep.ok, return; end
    % Parsed: no unknown names. 0x1, the shape the former setdiff returned, so
    % the dispatch note alpha_unresolved stays bit-identical (CoCoME, 7 notes).
    unresolved = cell(0, 1);

    % --- Evaluate at c_src ± delta ---
    src_safe = make_safe_name(src_sym);
    c_src = c_global(src_idx);
    delta = max(abs(c_src) * 1e-7, 1e-10);

    try
        ws_plus = prep.ws;
        ws_plus.(src_safe) = c_src + delta;
        f_plus = eval_expr_in_workspace(prep.rhs_safe, ws_plus);

        ws_minus = prep.ws;
        ws_minus.(src_safe) = c_src - delta;
        f_minus = eval_expr_in_workspace(prep.rhs_safe, ws_minus);

        if isfinite(f_plus) && isfinite(f_minus)
            alpha = (f_plus - f_minus) / (2 * delta);
        end
    catch
        % eval failed — expression not evaluatable
    end
end
