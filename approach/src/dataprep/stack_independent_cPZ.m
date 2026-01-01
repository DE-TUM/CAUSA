function Z_stacked = stack_independent_cPZ(Z1, Z2, checkCenters, centerTol)
    % STACK_INDEPENDENT_CPZ Stack independent uncertainty generators (ξ-product)
    %
    % Constructs joint parameter space by concatenating generators from
    % independent uncertainty sources. This realizes the ξ-product:
    %   Ξ_M = [-1,1]^{p1} × [-1,1]^{p2} = [-1,1]^{p1+p2}
    %
    % This is the "aggregation (embedding)" operation from the paper,
    % NOT intersection. It expands the parameter space dimension.
    %
    % INPUTS:
    %   Z1, Z2       - conZonotope in same state space (same dimension)
    %   checkCenters - if true, require identical centers (default: true)
    %   centerTol    - tolerance for center equality check (default: 1e-6)
    %
    % OUTPUT:
    %   Z_stacked - conZonotope with concatenated generators
    %               #generators = #gens(Z1) + #gens(Z2)
    %               parameter dimension = p1 + p2
    %
    % OPERATION:
    %   - Center: c = c1 (requires c1 ≈ c2 if checkCenters=true)
    %   - Generators: G = [G1 | G2] (horizontal concatenation)
    %   - Constraints: A = [A1 0; 0 A2], b = [b1; b2] (padded stacking)
    %
    % NOTE: For SHARED generators (same ξ_i in multiple sources),
    %       use sh_cols()-style merging instead.
    %
    % SEE ALSO: model_aggregation, enforce_consistency

    if nargin < 3, checkCenters = true; end
    if nargin < 4, centerTol = 1e-6; end

    % Validate state dimensions match
    n = size(Z1.c, 1);
    assert(size(Z2.c, 1) == n, ...
        'stack_independent_cPZ: State dimensions must match (Z1: %d, Z2: %d)', n, size(Z2.c, 1));

    % Validate centers are consistent (same nominal state)
    if checkCenters
        centerDiff = norm(Z1.c - Z2.c);
        if centerDiff >= centerTol
            error(['stack_independent_cPZ: Centers must be consistent (same nominal state).\n' ...
                   'Found ||c1 - c2|| = %.2e >= tolerance %.2e\n' ...
                   'Z1.c = %s\n' ...
                   'Z2.c = %s\n' ...
                   'Hint: All uncertainties for a model must share the same nominal center.\n' ...
                   '      Set options.checkCenters=false to disable this check.'], ...
                   centerDiff, centerTol, mat2str(Z1.c'), mat2str(Z2.c'));
        end
    end

    % Keep center (no summation - uncertainties describe same state)
    c_stacked = Z1.c;

    % Concatenate generators (independent ξ parameters)
    m1 = size(Z1.G, 2);
    m2 = size(Z2.G, 2);
    G_stacked = [Z1.G, Z2.G];  % [n × m1, n × m2] → n × (m1+m2)

    % Combine constraints independently
    % A applies to generators; pad to new width (m1 + m2)
    if size(Z1.A, 1) == 0 && size(Z2.A, 1) == 0 % OD2b B4: rows, not isempty
        A_stacked = zeros(0, 0);
        b_stacked = zeros(0, 1);
    else
        % Pad constraint matrices
        if size(Z1.A, 1) == 0
            A1_pad = zeros(0, m1 + m2);
            b1_pad = zeros(0, 1);
        else
            A1_pad = [cz_norm_Ab(Z1.A, Z1.b, m1), zeros(size(Z1.A, 1), m2)];  % Pad with zeros for Z2's generators
            b1_pad = Z1.b;
        end

        if size(Z2.A, 1) == 0
            A2_pad = zeros(0, m1 + m2);
            b2_pad = zeros(0, 1);
        else
            A2_pad = [zeros(size(Z2.A, 1), m1), cz_norm_Ab(Z2.A, Z2.b, m2)];  % Pad with zeros for Z1's generators
            b2_pad = Z2.b;
        end

        A_stacked = [A1_pad; A2_pad];
        b_stacked = [b1_pad; b2_pad];
    end

    % Construct stacked conZonotope
    Z_stacked = conZonotope(c_stacked, G_stacked, A_stacked, b_stacked);
end
