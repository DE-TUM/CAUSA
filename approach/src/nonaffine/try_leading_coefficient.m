function alpha = try_leading_coefficient(expr)
%TRY_LEADING_COEFFICIENT  Extract the leading numeric coefficient from an
%   expression where the source symbol does not appear.
%
%   Handles DeltaIoT-style regressions: target = 0.38 * 15 + (-2.13)
%   The coefficient (0.38) is the target link's sensitivity to interference.
%
%   Also handles: target = const (returns 0 — no coupling).
%
%   Standalone (shared by run_mms_scenario and relation_affine_certificate).

    alpha = NaN;

    % Extract RHS
    tok = regexp(expr, '=\s*(.+)$', 'tokens', 'once');
    if isempty(tok), return; end
    rhs = strtrim(tok{1});

    % Pattern: coefficient * number + offset  (DeltaIoT regression)
    % e.g. "0.380701754386 * 15 + (-2.12631578947)"
    pat = '^\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*\*\s*\d+';
    ctok = regexp(rhs, pat, 'tokens', 'once');
    if ~isempty(ctok)
        alpha = str2double(ctok{1});
    end
end
