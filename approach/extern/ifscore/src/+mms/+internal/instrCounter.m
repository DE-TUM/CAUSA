function out = instrCounter(op, cat)
% INSTRCOUNTER - the single persistent operation-category counter registry
% (Section 11 evaluation instrumentation). Internal; use
% mms.instr.enable / reset / bump / snapshot.
%
% SEMANTICS-NEUTRAL: this registry only counts. It mints no ids, allocates
% no sets, and changes no verdict or set. When disabled (the default) every
% bump is a cheap no-op, so production and the core test suite are
% unaffected. The six categories partition every operation on every
% propagation path (Section 11 taxonomy):
%   coupling    - relational coupling / joint construction
%   projection  - projection / bookkeeping (project, unionIds, dedup)
%   intersect   - intersection
%   lp          - continuous LP feasibility / support calls
%   gf2elim     - GF(2) elimination calls
%   branch      - piecewise branch enumeration

persistent EN C
if isempty(EN), EN = false; end
if isempty(C), C = zeroCounts(); end

switch op
    case 'enable'
        EN = logical(cat); out = EN;
    case 'isEnabled'
        out = EN;
    case 'reset'
        C = zeroCounts(); out = C;      % reset zeroes counts, keeps EN
    case 'bump'
        if EN, C.(cat) = C.(cat) + 1; end
        out = [];
    case 'snapshot'
        out = C;
    otherwise
        error('mms:internal', 'Unknown instrCounter op "%s".', op);
end
end

function C = zeroCounts()
C = struct('coupling', 0, 'projection', 0, 'intersect', 0, ...
    'lp', 0, 'gf2elim', 0, 'branch', 0);
end
