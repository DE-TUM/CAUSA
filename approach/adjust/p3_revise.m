function sc = p3_revise(sc, names, k)
%P3_REVISE  The RQ3 intervention (EVAL_DEFINITIONS 3, ARM2 0): for each named
%   source, G_s -> k_s * G_s with its centre and its own rows (A_s, b_s)
%   unchanged; k_s = 0 is removal. In memory, on a load_mms_scenario struct.
    U = sc.uncertainties;
    for j = 1:numel(names)
        i = find(strcmp(sc.symbols, names{j}), 1);
        u = find([U.global_row] == i, 1);
        if isempty(u), error('p3:notASource', '"%s" has no declared set', names{j}); end
        Z = U(u).Z;
        if isempty(Z.A)
            U(u).Z = conZonotope(Z.c, Z.G * k(j));
        else
            U(u).Z = conZonotope(Z.c, Z.G * k(j), Z.A, Z.b);
        end
    end
    sc.uncertainties = U;
end
