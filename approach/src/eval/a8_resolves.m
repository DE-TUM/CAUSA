function tf = a8_resolves(name, nm, prop0, eps_e, tol)
%A8_RESOLVES  1 if scaling NAME brings r_e within eps_e, 0 if not, NaN if
%   undefined: no pick (''), or the rerun value prop0 is NaN. OD2b F34: the
%   old local resolves returned 0 for an undefined rerun.
    tf = NaN;
    j = find(strcmp(nm, name), 1);
    if isempty(name) || isempty(j) || isnan(prop0(j)), return; end
    tf = double(prop0(j) <= eps_e + tol);
end
