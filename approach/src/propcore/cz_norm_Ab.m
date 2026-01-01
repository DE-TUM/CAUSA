function [A, b] = cz_norm_Ab(A, b, p)
%CZ_NORM_AB  Normalise a constraint block to (rows x p), p = number of
%   generator columns (OD2b amendment B4).
%
%   [A, b] = cz_norm_Ab(A, b, p)
%
%   The emptiness of a constraint block is a question about its ROWS, never
%   about isempty(A): isempty is true for an m x 0 block, whose rows 0 = b_i
%   are infeasible when b_i ~= 0. The idiom `if isempty(A), A = zeros(0,p); end`
%   deleted those rows and read an empty set as unconstrained.
%     no rows          -> zeros(0, p), zeros(0, 1)   (the one empty shape)
%     rows, 0 columns  -> zeros(m, p): the rows reference no generator, so their
%                         coefficients are 0; 0 = b_i is kept, never dropped
%     rows, p columns  -> unchanged
%     anything else    -> error mmscore:cz:shapeMismatch (a programming error,
%                         F36's class; never read as unconstrained)
    if isempty(b), b = zeros(0, 1); end
    b = b(:);
    m = size(A, 1);
    if m == 0
        A = zeros(0, p); b = zeros(0, 1); return;
    end
    if numel(b) ~= m
        error('mmscore:cz:shapeMismatch', 'constraint block has %d rows but b has %d entries', m, numel(b));
    end
    if size(A, 2) == 0 && p > 0
        A = zeros(m, p); return;
    end
    if size(A, 2) ~= p
        error('mmscore:cz:shapeMismatch', 'constraint block has %d columns, the generators %d', size(A, 2), p);
    end
end
