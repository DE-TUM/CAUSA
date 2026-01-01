function ok = zref_usable(e)
%ZREF_USABLE  May a reader take a number from edge E's z_ref? (OD2b B3, user condition 3)
%
%   true only when the edge's authoritative label (e.z_ref_status, set by
%   runScenario from the three-valued LP decision) is 'ok'. 'empty' and
%   'undecided' make every magnitude / value read from z_ref UNDEFINED (NaN):
%   the set's geometry is not consulted, because it is not a reliable carrier
%   of emptiness (CORA's reduce strips the empty marker to a 0-column row that
%   reads as a point). An edge recorded before the label existed has no field
%   and is treated as 'ok' (pre-OD2b dumps only).
%   tests/test_od2b_zref_label.m asserts that every z_ref reader in the
%   repository either calls this or is a listed structural/diagnostic use.
    ok = ~isfield(e, 'z_ref_status') || strcmp(e.z_ref_status, 'ok');
end
