function [val, D, st] = p3_measure(sc, element, kind)
%P3_MEASURE  Re-propagate through the module and read the rule's quantity:
%   kind 'mag' -> r_e = hw(D_e); kind 'limit_hi' -> hi(D_e). NaN if D_e undefined.
    S = mmscore.state.compute(sc);
    e = mmscore.state.of(S, element);
    st = e.D_status; D = e.D;
    if ~strcmp(st, 'ok'), val = NaN; return; end
    if strcmp(kind, 'mag'), val = (D(2) - D(1)) / 2; else, val = D(2); end
end
