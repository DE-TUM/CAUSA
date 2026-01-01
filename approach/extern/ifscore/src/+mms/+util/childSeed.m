function seed = childSeed(masterSeed, label)
% CHILDSEED - deterministic, platform-independent child seed (design rule
% 7): uint32 from the first 4 bytes of SHA-256("<master>|<label>").

if ~(isnumeric(masterSeed) && isscalar(masterSeed) && mod(masterSeed,1) == 0)
    error('mms:dimension_mismatch', 'masterSeed must be an integer scalar.');
end
if ~(ischar(label) || (isstring(label) && isscalar(label)))
    error('mms:dimension_mismatch', 'label must be a char vector or string.');
end
h = mms.internal.sha256Hex(sprintf('%d|%s', masterSeed, char(label)));
seed = uint32(hex2dec(h(1:8)));
end
