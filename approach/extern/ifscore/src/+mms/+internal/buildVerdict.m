function verdict = buildVerdict(Z)
% BUILDVERDICT - shared verdict construction (Corollary 1: on forests the
% verdict is if-and-only-if correct; consistent iff every set nonempty).

emptyModels = [];
for i = 1:numel(Z)
    if mms.decide.isEmpty(Z{i})
        emptyModels(end+1) = i; %#ok<AGROW>
    end
end
verdict = struct( ...
    'consistent', isempty(emptyModels), ...
    'emptyModels', emptyModels, ...
    'sets', {Z});
end
