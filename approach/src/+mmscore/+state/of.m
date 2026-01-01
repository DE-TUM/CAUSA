function st = of(S, symbol)
%OF  One element's record from mmscore.state.compute.
    i = find(strcmp(S.symbols, symbol), 1);
    if isempty(i)
        error('mmscore:state:unknownElement', 'no element "%s"', symbol);
    end
    st = S.el(i);
end
