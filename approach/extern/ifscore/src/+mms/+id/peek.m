function n = peek()
% PEEK - current identity-counter value without minting (API.md 1).

n = mms.internal.idCounter('peek', 0);
end
