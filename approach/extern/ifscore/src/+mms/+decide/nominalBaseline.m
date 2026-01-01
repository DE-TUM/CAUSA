function label = nominalBaseline(rels, nom, inj)
% NOMINALBASELINE - the naive "point" check, the MATLAB mirror of ENSURE's
% org.ensure.core.oracle.NominalBaseline. It evaluates every relation at each
% attribute's NOMINAL value and returns 'consistent' iff all relations hold,
% ignoring the admissible set entirely.
%
%   label = mms.decide.nominalBaseline(rels, nom)
%   label = mms.decide.nominalBaseline(rels, nom, inj)
%
% Inputs (exact rationals as [num den] pairs, den > 0):
%   rels : 1xR struct array, each with
%            .relation  'eq' | 'le'
%            .terms     1xT struct with .attr (char), .coeff ([num den])
%            .rhs       [num den]
%   nom  : containers.Map attr-id (char) -> [num den] nominal value
%   inj  : optional struct .target (char, '' for none) .delta ([num den])
%          .relation ('eq'/'le' of the target). Mirrors ENSURE's unified sign
%          convention: le target rhs - delta, eq target rhs + delta. Drift
%          cases carry no injection, so this defaults to none.
%
% This decider reads ONLY nom - never the set centre c. It is deliberately NOT
% the oracle: the oracle (mms.decide.isEmpty via the reified system) decides
% feasibility of the whole admissible set; this asks only whether the single
% nominal point satisfies the relations. The gap between the two is the drift
% signal (2a false-consistent / 2b false-inconsistent).

if nargin < 3, inj = struct('target', '', 'delta', [0 1]); end

label = 'consistent';
for r = 1:numel(rels)
    R = rels(r);
    % Uncertainty-encoding (source->model fan-out) edges, id prefix "src:", define how a model's set is
    % generated from an explicit source node; they are part of the set representation, not cross-model
    % consistency relations, so the nominal point-check skips them (the oracle still sees them). Mirrors
    % ENSURE's NominalBaseline.ENCODING_PREFIX.
    if isfield(R, 'id') && startsWith(R.id, 'src:')
        continue;
    end
    lhs = [0 1];
    for t = 1:numel(R.terms)
        v = nom(R.terms(t).attr);                 % nominal value of this attribute
        lhs = addF(lhs, mulF(R.terms(t).coeff, v));
    end
    rhs = R.rhs;
    if ~isempty(inj.target) && isfield(R, 'id') && strcmp(R.id, inj.target) ...
            && ~(inj.delta(1) == 0)
        if strcmp(R.relation, 'le')
            rhs = addF(rhs, [-inj.delta(1), inj.delta(2)]);   % rhs - delta
        else
            rhs = addF(rhs, inj.delta);                        % rhs + delta
        end
    end
    if strcmp(R.relation, 'le')
        holds = leF(lhs, rhs);
    else
        holds = eqF(lhs, rhs);
    end
    if ~holds
        label = 'inconsistent';
        return;
    end
end
end

% ---- exact rational helpers ([num den], den > 0) ------------------------
function f = reduceF(f)
n = f(1); d = f(2);
if d < 0, n = -n; d = -d; end
if n == 0, f = [0 1]; return; end
g = gcd(abs(n), d);
f = [n / g, d / g];
end
function f = mulF(a, b)
f = reduceF([a(1) * b(1), a(2) * b(2)]);
end
function f = addF(a, b)
f = reduceF([a(1) * b(2) + b(1) * a(2), a(2) * b(2)]);
end
function tf = eqF(a, b)
tf = a(1) * b(2) == b(1) * a(2);
end
function tf = leF(a, b)
tf = a(1) * b(2) <= b(1) * a(2);   % dens positive by construction
end
