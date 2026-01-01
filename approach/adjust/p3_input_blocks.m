function B = p3_input_blocks(S, symbol)
%P3_INPUT_BLOCKS  Amendment A8 (docs/amendments/A8.md): the half-width of an element's
%   delivered image D (an input of a nonlinear relation) and its split by owner block: for
%   every owner of the element's columns (a source, or 'lambda:<key>' of an upstream
%   remainder) the masked xi-range half-width (as mmscore.state.attribution). If the element's
%   Xi separates across blocks (no row touches two owners), hw = sum of the blocks, and the
%   width under a revision is sum_s a_s k_s + sum_r' a_r' (scaled remainder of r'). Read-only.
%   B.symbol, B.hw (hw(D)), B.owners (cellstr), B.a (one per owner), B.separable (logical),
%   B.status ('ok' or the D status).
    st = mmscore.state.of(S, symbol);
    B = struct('symbol', symbol, 'hw', 0, 'owners', {{}}, 'a', zeros(1, 0), 'separable', true, 'status', st.D_status);
    if ~strcmp(st.D_status, 'ok'), return; end
    B.hw = (st.D(2) - st.D(1)) / 2;
    if B.hw == 0, return; end
    sys = mmscore.state.system(S, symbol);
    used = find(sys.g ~= 0 | any(sys.R ~= 0, 1));
    for r = 1:size(sys.R, 1)
        o = unique(sys.owner(used(sys.R(r, used) ~= 0)));
        if numel(o) > 1, B.separable = false; end
    end
    own = unique(sys.owner(used(~cellfun(@isempty, sys.owner(used)))), 'sorted');
    for k = 1:numel(own)
        g = sys.g .* strcmp(sys.owner, own{k});
        if ~any(g), continue; end
        [lo, hi, stt] = mmscore.state.xiRange(g, 0, sys.R, sys.rhs, false);
        if ~strcmp(stt, 'ok'), error('p3:inputBlocks', 'block LP for "%s" in "%s": %s', own{k}, symbol, stt); end
        B.owners{end+1} = own{k}; B.a(end+1) = (hi - lo) / 2;
    end
end
