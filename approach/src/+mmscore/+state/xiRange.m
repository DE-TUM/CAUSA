function [lo, hi, st, lp] = xiRange(g, k, R, rhs, export)
%XIRANGE  min / max of g*xi + k over { R xi = rhs, |xi| <= 1 }  (S6).
%
%   The free variables are already substituted out (mmscore.state.compute
%   composes every element as an affine form over the factor columns, pivoting
%   on each unknown's first equation, and keeps every further equation as a
%   row of R). This function scales and solves, as PREREG (eval_fix/lp_scaling)
%   §1(2)-(3):
%     - only the columns that occur are kept;
%     - with no row the optimum is k -+ ||g||_1 exactly (dual y = 0);
%     - otherwise the objective and every row are divided by their largest
%       absolute entry, linprog is called with its default options, and the
%       optimum is multiplied back;
%     - an infeasible exit is confirmed by the phase-1 residual LP before
%       'empty' is reported; anything else unconfirmed is 'solver_failure'.
%   No tolerance, clamp or snap is applied to the result.
%
%   LP (struct) records the instance when EXPORT is true, for the certificate
%   check (tools/lp_certificate.py): cols, g, k, R, rhs, lo, hi.

    if nargin < 5, export = false; end
    lo = []; hi = []; st = 'solver_failure';
    lp = struct([]);
    g = full(g(:)');
    if isempty(R), R = zeros(0, numel(g)); rhs = zeros(0, 1); end
    R = full(R); rhs = full(rhs(:));
    cols = find(g ~= 0 | any(R ~= 0, 1));
    gc = g(cols); Rc = R(:, cols);
    keep = any(Rc ~= 0, 2);
    if any(~keep & rhs ~= 0), st = 'empty'; return; end
    Rc = Rc(keep, :); rc = rhs(keep);

    if isempty(Rc)
        s = sum(abs(gc));
        lo = k - s; hi = k + s; st = 'ok';
    else
        ri = max(abs(Rc), [], 2);
        Rs = Rc ./ ri; bs = rc ./ ri;
        sg = max(abs(gc));
        nb = numel(cols);
        opts = optimoptions('linprog', 'Display', 'none');
        lb = -ones(nb, 1); ub = ones(nb, 1);
        if sg == 0
            [~, ~, ef] = linprog(zeros(nb, 1), [], [], Rs, bs, lb, ub, opts);
            if ef == 1, lo = k; hi = k; st = 'ok';
            else, st = confirm_empty(Rs, bs, nb);
            end
        else
            gs = gc / sg;
            [~, fmin, ef1] = linprog(gs(:), [], [], Rs, bs, lb, ub, opts);
            [~, fmax, ef2] = linprog(-gs(:), [], [], Rs, bs, lb, ub, opts);
            if ef1 == 1 && ef2 == 1
                lo = k + fmin * sg; hi = k - fmax * sg; st = 'ok';
            elseif ef1 == -2 || ef2 == -2
                st = confirm_empty(Rs, bs, nb);
            end
        end
    end
    if export
        lp = struct('cols', cols, 'g', gc, 'k', k, 'R', Rc, 'rhs', rc, ...
                    'lo', lo, 'hi', hi, 'status', st);
    end
end

function st = confirm_empty(A, b, p)
%CONFIRM_EMPTY  min ||A xi - b||_1 over the box; a positive optimum certifies
%   infeasibility (ancestor_state.m:347-366, same threshold).
    m = size(A, 1);
    Aub = [A, -eye(m); -A, -eye(m)];
    bub = [b; -b];
    f = [zeros(p, 1); ones(m, 1)];
    lb = [-ones(p, 1); zeros(m, 1)];
    ub = [ones(p, 1); inf(m, 1)];
    [~, fv, ef] = linprog(f, Aub, bub, [], [], lb, ub, optimoptions('linprog', 'Display', 'none'));
    if ef == 1 && fv > 1e-9
        st = 'empty';
    else
        st = 'solver_failure';
    end
end
