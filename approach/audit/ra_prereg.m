function P = ra_prereg()
%RA_PREREG  Pre-registered constants of the rule audit (audit/PREREGISTRATION.md).
%   Changing any value here changes the pre-registration; do not.

    P.TOL_T      = 1e-9;          % strict feasibility: t* > TOL_T
    P.NEAR_LO    = P.TOL_T / 10;  % near-boundary band on t*
    P.NEAR_HI    = P.TOL_T * 10;
    P.VSTAR_NEAR = P.TOL_T * 10;  % infeasibility distance flagged near-boundary
    P.DNF_MAX    = 4096;          % conjunctions per query; above: error, never truncate
    P.MUS_MAX    = 16;            % defined rules per group for exhaustive MUS enumeration
    P.LP = optimoptions('linprog', ...
        'Algorithm', 'dual-simplex-highs', ...
        'ConstraintTolerance', 1e-9, ...
        'OptimalityTolerance', 1e-9, ...
        'Display', 'off');
end
