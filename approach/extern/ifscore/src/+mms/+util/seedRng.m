function rs = seedRng(masterSeed, label)
% SEEDRNG - the single RNG entry point (design rule 7): a fresh RandStream
% seeded from the SHA-256 child seed; byte-identical reruns. Library code
% never touches the global stream.

rs = RandStream('threefry4x64_20', 'Seed', ...
    double(mms.util.childSeed(masterSeed, label)));
end
