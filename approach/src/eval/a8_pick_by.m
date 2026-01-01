function nmax = a8_pick_by(vals, nm)
%A8_PICK_BY  The name with the largest score; NaN scores take no part.
%   All scores NaN -> '' (undefined pick). OD2b F34: the old local pick_by
%   mapped NaN to -inf, so an all-NaN vector picked the first name.
    nmax = '';
    ok = ~isnan(vals);
    if ~any(ok), return; end
    idx = find(ok);
    [~, i] = max(vals(ok));
    nmax = nm{idx(i)};
end
