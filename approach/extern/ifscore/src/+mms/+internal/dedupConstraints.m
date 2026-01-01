function [A2, b2] = dedupConstraints(A, b, ids)
% DEDUPCONSTRAINTS - Phase 6 (v1.1): emission-time constraint-signature
% dedup (PHASE6_DESIGN). Keeps one representative per distinct coupling
% signature, drops vacuous 0=0 rows, and ALWAYS retains 0*xi=b~=0 rows (the
% emptiness certificate). Preserves the exact feasible set of xi.
%
% IDENTITY-PURE: reads `ids` only to key signatures and edits ROWS only.
% It NEVER mints and never touches columns/ids. If any path here ever
% needed a fresh id, that would violate the design premise (dedup drops,
% never creates) and must be reported, not worked around - so there is no
% call to mms.id.mint anywhere in this file, by construction.
%
% Signature (PHASE6_DESIGN §1): a non-empty-support row is value-normalized
% by its first-nonzero coefficient (over generator-id order), so all exact
% scalar multiples - including sign flips like x_a-x_b vs x_b-x_a - share
% one key. A row is dropped only after a LOCAL pairwise check that it is an
% exact scalar multiple of the retained representative (no rank reasoning).
% The retained row is stored SIGN-CANONICAL (first nonzero coefficient > 0),
% giving byte-identical representatives regardless of inward/outward
% emission order.

tolZ = 1e-12;                          % support / zero-row detection
m = size(A, 1);
if m == 0
    A2 = A; b2 = b; return;
end

rows = {}; rhs = [];                    % retained (sign-canonical) rows
byKey = containers.Map('KeyType', 'char', 'ValueType', 'any');

for i = 1:m
    row = A(i, :); beta = b(i);
    nz = find(abs(row) > tolZ);

    if isempty(nz)
        if abs(beta) > tolZ
            % INFEASIBLE certificate 0*xi = beta~=0: retain (never a
            % droppable duplicate - dropping it could flip empty->consistent)
            rows{end+1} = row; rhs(end+1, 1) = beta; %#ok<AGROW>
        end
        % else ZERO row (0=0): vacuous, drop
        continue;
    end

    % sign-canonical stored form (exact +-1 scaling; preserves feasible set)
    sgn = sign(row(nz(1)));
    crow = row * sgn; cbeta = beta * sgn;

    % value-normalized hash key (catches general scalar multiples)
    v = row(nz(1));
    ncoef = row(nz) / v; nrhs = beta / v;
    parts = arrayfun(@(k) sprintf('%d:%.12g', ids(nz(k)), ncoef(k)), ...
        1:numel(nz), 'UniformOutput', false);
    key = [strjoin(parts, ','), sprintf('|%.12g', nrhs)];

    isDup = false;
    if isKey(byKey, key)
        for c = byKey(key)               % candidate retained rows (same key)
            r = rows{c}; rb = rhs(c);
            rn = find(abs(r) > tolZ);
            k = crow(rn(1)) / r(rn(1));   % local exact-multiple verification
            if norm(crow - k * r, inf) <= 1e-9 * max(1, norm(r, inf)) ...
                    && abs(cbeta - k * rb) <= 1e-9 * max(1, abs(rb) + 1)
                isDup = true; break;
            end
        end
    end

    if ~isDup
        rows{end+1} = crow; rhs(end+1, 1) = cbeta; %#ok<AGROW>
        idx = numel(rows);
        if isKey(byKey, key), byKey(key) = [byKey(key), idx];
        else, byKey(key) = idx; end
    end
end

if isempty(rows)
    A2 = zeros(0, size(A, 2)); b2 = zeros(0, 1);
else
    A2 = zeros(numel(rows), size(A, 2));
    for i = 1:numel(rows), A2(i, :) = rows{i}; end
    b2 = rhs(:);
end
end
