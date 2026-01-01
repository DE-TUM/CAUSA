function ids = mint(k)
% MINT - mint k fresh generator identities from the session-global counter.
% The ONLY minting site in the library (design rule 3 / API.md 1).
%
% Syntax:
%   ids = mms.id.mint(k)   % 1xk int64, strictly increasing

if ~(isnumeric(k) && isscalar(k) && k >= 0 && mod(k,1) == 0)
    error('mms:invalid_ids', 'mint expects a nonnegative integer count.');
end
ids = mms.internal.idCounter('mint', k);
end
