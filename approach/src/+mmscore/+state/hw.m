function w = hw(st, which)
%HW  Half-width of D ('D') or B ('B'). r_e = hw(st,'D') (OD1), rho_e = hw(st,'B').
%   Throws mmscore:state:undefined unless the set's status is 'ok': an undefined
%   or empty set has no width, and no placeholder is ever returned (OD2).
    if ~strcmp(st.([which '_status']), 'ok')
        error('mmscore:state:undefined', '%s of "%s" is %s (%s)', which, st.symbol, ...
            st.([which '_status']), strjoin(st.reasons, ';'));
    end
    s = st.(which);
    w = (s(2) - s(1)) / 2;
end
