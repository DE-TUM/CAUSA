function vals = support(S, D)
% SUPPORT - support function h_S(d) = max_{x in S} d'x for each direction
% column of D (API.md 3); the exactness-comparison primitive of Sec. 7.1.
% Boolean coordinates are embedded {0,1} in R (Sec. 4.1); unions take the
% max over members (App. F.2); empty sets give -Inf, both syntactic and
% semantic.
%
% Reuse (approved): the continuous LP delegates to CORA's supportFunc on
% the cora() view of the set.

if ~(isnumeric(D) && ismatrix(D))
    error('mms:dimension_mismatch', 'D must be a numeric direction matrix.');
end
k = size(D, 2);

switch class(S)
    case 'mms.rep.CZ'
        if size(D, 1) ~= S.n
            error('mms:dimension_mismatch', ...
                'directions must have %d rows.', S.n);
        end
        if mms.decide.isEmpty(S)
            vals = -inf(1, k);
            return;
        end
        vals = zeros(1, k);
        if S.nGen == 0                       % singleton {c}
            vals = D' * S.c;
            vals = reshape(vals, 1, k);
            return;
        end
        czo = cora(S);
        for j = 1:k
            mms.instr.bump('lp');   % category 4: continuous support (LP) call
            vj = supportFunc(czo, D(:, j), 'upper');
            if ~isscalar(vj)
                % The LP failed and CORA propagated its empty result rather
                % than raising: conZonotope/supportFunc_ returns [] and its
                % 3-output form then dies on cZ.c + cZ.G*ksi with an empty
                % ksi. Seen on a product-mode set with n = 2, 3638
                % generators and 3636 constraints of rank 3618 - a single
                % POINT carried by a hugely redundant representation.
                %
                % NO VALUE MAY BE SUBSTITUTED. The set is NOT empty (the
                % isEmpty guard above did not fire), and exact-rational Z3
                % gives a finite support in every axis direction, so -Inf,
                % +Inf and skipping are all wrong answers. Raise instead, and
                % say enough to identify the set.
                error('mms:lp_failed', ...
                    ['the support LP returned a non-scalar (%s, %d ' ...
                     'element(s)) for direction %d of %d on a NON-empty set ' ...
                     'with n = %d, %d generator(s), %d constraint(s) of ' ...
                     'rank %d. No value can be substituted; the set has a ' ...
                     'finite support in this direction.'], ...
                    class(vj), numel(vj), j, k, S.n, S.nGen, S.nCon, ...
                    rank(S.A));
            end
            vals(j) = vj;
        end

    case 'mms.rep.LZ'
        if size(D, 1) ~= S.n
            error('mms:dimension_mismatch', ...
                'directions must have %d rows.', S.n);
        end
        if mms.decide.isEmpty(S)
            vals = -inf(1, k);
            return;
        end
        X = double(enumerate(S));            % {0,1} embedding, small cosets
        vals = max(D' * X, [], 2)';

    case 'mms.rep.MixedSet'
        if size(D, 1) ~= S.pc + S.pb
            error('mms:dimension_mismatch', ...
                'directions must have %d rows.', S.pc + S.pb);
        end
        if mms.decide.isEmpty(S)
            vals = -inf(1, k);
            return;
        end
        vals = zeros(1, k);
        if ~isempty(S.continuous)
            vals = vals + mms.decide.support(S.continuous, D(1:S.pc, :));
        end
        if ~isempty(S.boolean)
            vals = vals + mms.decide.support(S.boolean, D(S.pc+1:end, :));
        end

    case 'mms.rep.SetUnion'
        if S.nMembers == 0
            vals = -inf(1, k);
            return;
        end
        vals = -inf(1, k);
        for i = 1:S.nMembers
            vals = max(vals, mms.decide.support(S.members{i}, D));
        end

    otherwise
        error('mms:dimension_mismatch', ...
            'support expects a mms.rep set, got %s.', class(S));
end
end
