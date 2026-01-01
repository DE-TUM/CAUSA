function [npass, nfail] = test_od2b_zref_label()
%TEST_OD2B_ZREF_LABEL  OD2b amendment B3 (user conditions 1-3).
%   (1) STATIC: every .m file in src/, experiments/, phase2-gate/ that reads an
%       edge's z_ref either decides through zref_usable (the authoritative
%       label) or is a listed structural / writer / diagnostic use that takes no
%       magnitude and decides no emptiness from it. A new reader fails here.
%   (2) cz_feasibility is three-valued and 'infeasible' carries an exactly
%       verified certificate: the marker, the 0-column row reduce leaves,
%       the [9,11] & x <= 5 system; a box-only system is 'feasible'.
%   (3) splitHalf calls and_ only when the bound cuts: [9,11] at x <= 5 ->
%       'empty'; the opposite half x >= 5 -> 'whole'; at x <= 10 -> 'cut'.
%   (4) readers take the label, not the geometry: an edge labelled 'empty'
%       whose z_ref is a POINT gives NaN in certified_extent_lp and
%       edge_radius; the same point labelled 'ok' gives 0.

    npass = 0; nfail = 0;
    fprintf('============ TEST: OD2b z_ref label (B3) ============\n');

    % (1)
    allow = {'src/+mmscore/+prop/runScenario.m', ...      % history copy of the event
             'src/trace/trace_event.m', ...                % constructor (sets the label)
             'src/eval/apply_tightening_collateral.m', ... % writer: zeroes columns, keeps the label
             'phase2-gate/corpus_parity.m', 'phase2-gate/incr_equiv_gate.m', ...
             'phase2-gate/verify_oracle_parity.m', 'phase2-gate/diag_compare.m', ...
             'phase2-gate/diag_ifs_edges.m', 'phase2-gate/diag_remainder.m', ...
             'phase2-gate/gate_automotive_mmsprop.m'};    % structural: remainder column check
    R = mmscore.repoRoot(); bad = {}; nread = 0;
    for top = {'src', 'experiments', 'phase2-gate'}
        fl = dir(fullfile(R, top{1}, '**', '*.m'));
        for i = 1:numel(fl)
            txt = fileread(fullfile(fl(i).folder, fl(i).name));
            lines = regexp(txt, '\r?\n', 'split');
            reads = false;
            for L = lines
                l = strtrim(L{1});
                if startsWith(l, '%'), continue; end
                if ~isempty(regexp(l, '\.z_ref\>', 'once')) && isempty(regexp(l, '\.z_ref\s*=[^=]', 'once'))
                    reads = true; break;
                end
            end
            if ~reads, continue; end
            nread = nread + 1;
            rel = strrep(erase(fullfile(fl(i).folder, fl(i).name), [R filesep]), '\', '/');
            if ~contains(txt, 'zref_usable(') && ~ismember(rel, allow), bad{end + 1} = rel; end %#ok<AGROW>
        end
    end
    [npass, nfail] = check(isempty(bad) && nread > 0, sprintf('(1) %d files read z_ref; not routed through zref_usable and not listed: {%s}', ...
        nread, strjoin(bad, ', ')), npass, nfail);

    % (2)
    M = cz_empty_marker(2);
    [s1, c1] = cz_feasibility(M.A, M.b);
    [s2, c2] = cz_feasibility(zeros(1, 0), 1);                 % what reduce left of 0*xi = 1
    [s3, c3] = cz_feasibility([], [], 1, 5, 10);               % xi in [-1,1], 10 + xi <= 5
    s4 = cz_feasibility([1 1], 0.5);
    ok = strcmp(s1, 'infeasible') && c1.margin > 0 && strcmp(s2, 'infeasible') && c2.margin > 0 ...
        && strcmp(s3, 'infeasible') && c3.margin > 0 && strcmp(s4, 'feasible');
    [npass, nfail] = check(ok, sprintf('(2) cz_feasibility: marker %s (%s), stripped row %s, [9,11]&x<=5 %s (%s), box %s', ...
        s1, c1.how, s2, s3, c3.how, s4), npass, nfail);

    % (3)
    Z = conZonotope(10, 1);
    [~, a] = CS_Types.splitHalf(Z, 1, 5, polytope(1, 5), 1);
    [Yw, b] = CS_Types.splitHalf(Z, -1, -5, polytope(-1, -5), 1);
    [Yc, c] = CS_Types.splitHalf(Z, 1, 10, polytope(1, 10), 1);
    Ic = interval(Yc);
    ok = strcmp(a, 'empty') && strcmp(b, 'whole') && isequal(Yw.c, Z.c) && strcmp(c, 'cut') ...
        && abs(supremum(Ic) - 10) < 1e-9 && abs(infimum(Ic) - 9) < 1e-9;
    [npass, nfail] = check(ok, sprintf('(3) splitHalf: x<=5 %s, x>=5 %s, x<=10 %s [%g, %g]', a, b, c, infimum(Ic), supremum(Ic)), npass, nfail);

    % (4)
    P = reduce(conZonotope(zeros(2, 1), zeros(2, 1), 0, 1), 'girard', 200);   % reads as a point at 0
    ev = struct('source_id', 's', 'target_id', 't', 'blocked', false, 'timestamp', 1, 'z_ref', P, ...
                'z_ref_status', 'empty', 'relation_id', 'X');
    res = struct('graph', struct('edges', {{ev}}), ...
                 'scenario', struct('symbols', {{'s', 't'}}, 'uncertainties', struct('symbol', {}, 'Z', {})));
    r_e1 = certified_extent_lp(res, 't'); r_e2 = edge_radius(res, 't');
    res.graph.edges{1}.z_ref_status = 'ok';
    r_o1 = certified_extent_lp(res, 't'); r_o2 = edge_radius(res, 't');
    ok = isnan(r_e1) && isnan(r_e2) && r_o1 == 0 && r_o2 == 0;
    [npass, nfail] = check(ok, sprintf('(4) labelled empty: certified_extent_lp %g, edge_radius %g; labelled ok: %g, %g', ...
        r_e1, r_e2, r_o1, r_o2), npass, nfail);

    % (5) amendment B4: rows, not isempty -- an m x 0 block keeps its rows
    [A5, b5] = cz_norm_Ab(zeros(2, 0), [1; 0], 3);
    s5 = cz_feasibility(zeros(1, 0), 1);
    [~, ~, ~, st5] = lp_dim_halfwidth(struct('c', 0, 'G', zeros(1, 0), 'A', zeros(1, 0), 'b', 1), 1);
    threw = false; try, cz_assert_rows(zeros(1, 0), 'test'); catch ME, threw = strcmp(ME.identifier, 'mmscore:cz:zeroColumnRows'); end
    quiet = true; try, cz_assert_rows(zeros(0, 3), 'test'); cz_assert_rows([], 'test'); cz_assert_rows(ones(2, 3), 'test'); catch, quiet = false; end
    ok = isequal(size(A5), [2 3]) && all(A5(:) == 0) && isequal(b5, [1; 0]) && strcmp(s5, 'infeasible') ...
        && strcmp(st5, 'infeasible') && threw && quiet;
    [npass, nfail] = check(ok, sprintf('(5) m x 0 keeps rows: cz_norm_Ab %s, cz_feasibility(0=1) %s, lp_dim_halfwidth %s, assert fires %d, quiet otherwise %d', ...
        mat2str(size(A5)), s5, st5, threw, quiet), npass, nfail);
    fprintf('--- test_od2b_zref_label: %d passed, %d failed ---\n', npass, nfail);
end

function [np, nf] = check(c, msg, np, nf)
    if c, np = np + 1; fprintf('  [PASS] %s\n', msg);
    else, nf = nf + 1; fprintf('  [FAIL] %s\n', msg); end
end
