function s = canonicalJson(v)
% CANONICALJSON - jsonencode with struct fields ordered alphabetically at
% every level, so equal configs hash equally regardless of construction
% order (design rule 7).

s = jsonencode(orderRec(v));
end

function v = orderRec(v)
if isstruct(v)
    v = orderfields(v);
    fn = fieldnames(v);
    for i = 1:numel(v)
        for f = 1:numel(fn)
            v(i).(fn{f}) = orderRec(v(i).(fn{f}));
        end
    end
elseif iscell(v)
    v = cellfun(@orderRec, v, 'UniformOutput', false);
end
end
