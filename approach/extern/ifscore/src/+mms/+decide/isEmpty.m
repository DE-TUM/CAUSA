function [tf, cert] = isEmpty(S)
% ISEMPTY - authoritative semantic emptiness (API.md 3, design rule 2):
% LP feasibility over xi in [-1,1]^gamma, A*xi = b for the continuous block
% (Sec. 4), exact GF(2) elimination for the Boolean block (App. F.1);
% MixedSet empty iff any block empty; SetUnion empty iff all members empty.
%
% Certificates (API.md 3):
%   CZ feasible:    cert.xi  coefficient vector with A*xi = b, |xi| <= 1
%   CZ infeasible:  cert.y   Farkas witness, ||A'y||_1 < y'b (approved
%                            contract; 1e-9 fp gap tolerance governs this
%                            check only - the 1e-12 oracle-agreement
%                            tolerance is separate and untouched)
%   LZ nonempty:    cert.xi  satisfying GF(2) assignment (logical)
%
% Reuse: the continuous LP runs through linprog (Optimization Toolbox,
% declared runtime dependency) in an elastic formulation that yields the
% verdict and both certificates from one solve.

TOL_FEAS = 1e-9;   % fp Farkas gap / feasibility tolerance (approved)

cert = struct();
switch class(S)
    case 'mms.rep.CZ'
        if isEmptyRep(S)
            tf = true;
            return;
        end
        gam = S.nGen;
        m = S.nCon;
        if m == 0
            tf = false;                              % box always nonempty
            cert.xi = zeros(gam, 1);
            return;
        end
        if gam == 0
            % A is m x 0: system reads 0 = b
            [viol, i] = max(abs(S.b));
            tf = viol > TOL_FEAS;
            if tf
                y = zeros(m, 1); y(i) = sign(S.b(i));
                cert.y = y;                          % ||A'y||_1 = 0 < |b_i|
            else
                cert.xi = zeros(0, 1);
            end
            return;
        end
        % elastic LP: min 1'(sp + sm) s.t. A*xi + sp - sm = b,
        % xi in [-1,1], sp,sm >= 0; optimum 0 iff feasible; equality duals
        % of the optimum give the Farkas witness.
        mms.instr.bump('lp');   % category 4: continuous LP feasibility call
        f = [zeros(gam, 1); ones(2*m, 1)];
        Aeq = [S.A, eye(m), -eye(m)];
        lb = [-ones(gam, 1); zeros(2*m, 1)];
        ub = [ones(gam, 1); inf(2*m, 1)];
        opts = optimoptions('linprog', 'Display', 'none', ...
            'OptimalityTolerance', 1e-10, 'ConstraintTolerance', 1e-10);
        [z, fval, exitflag, ~, lambda] = ...
            linprog(f, [], [], Aeq, S.b, lb, ub, opts);
        if exitflag ~= 1
            error('mms:internal', ...
                'elastic feasibility LP did not converge (exitflag %d)', exitflag);
        end
        tf = fval > TOL_FEAS;
        if tf
            y = lambda.eqlin;
            if (y' * S.b - sum(abs(S.A' * y))) <= 0
                y = -y;                              % solver sign convention
            end
            cert.y = y;
        else
            cert.xi = z(1:gam);
        end

    case 'mms.rep.LZ'
        if isEmptyRep(S)
            tf = true;
            return;
        end
        % defensive re-elimination of the hidden GF(2) block (approved
        % rider: Phase-3 paths construct LZs too - never trust the flag
        % alone)
        [feas, xi] = mms.internal.gf2Feasible(S.Ab, S.bb);
        tf = ~feas;
        if feas
            cert.xi = xi;
        end

    case 'mms.rep.DZ'
        if isEmptyRep(S)
            tf = true;
            return;
        end
        % field-generic exact elimination of the hidden block (defensive
        % re-check, mirroring the LZ rider; Gate 10.3)
        [feas, xi] = mms.internal.fieldFeasible(S.field, S.A, S.b);
        tf = ~feas;
        if feas
            cert.xi = xi;
        end

    case 'mms.rep.MixedSet'
        tf = false;
        if ~isempty(S.continuous)
            [tfc, cc] = mms.decide.isEmpty(S.continuous);
            tf = tf || tfc;
            cert.continuous = cc;
        end
        if ~tf && ~isempty(S.boolean)
            [tfb, cb] = mms.decide.isEmpty(S.boolean);
            tf = tf || tfb;
            cert.boolean = cb;
        end
        if ~tf && ~isempty(S.discrete)
            [tfd, cd] = mms.decide.isEmpty(S.discrete);
            tf = tf || tfd;
            cert.discrete = cd;
        end

    case 'mms.rep.SetUnion'
        tf = true;
        for i = 1:S.nMembers
            if ~mms.decide.isEmpty(S.members{i})
                tf = false;
                cert.member = i;                     % a nonempty witness
                return;
            end
        end

    otherwise
        error('mms:dimension_mismatch', ...
            'isEmpty expects a mms.rep set, got %s.', class(S));
end
end
