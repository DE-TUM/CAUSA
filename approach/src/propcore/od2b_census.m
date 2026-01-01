function od2b_census(id, varargin)
%OD2B_CENSUS  Record that an OD2b site's condition held (eval_fix/od2b/PREREG.md §4).
%
%   od2b_census(ID, FMT, ...)   note = sprintf(FMT, ...)
%
%   A catchLog line with site 'od2b:<ID>'. Off unless MMSCORE_CATCH_LOG names a
%   file. Never changes control flow or any value: it only says that a branch
%   OD2b changes was taken, so the before-run can count what the change will
%   touch and the after-run can be checked against it.
    if isempty(getenv('MMSCORE_CATCH_LOG')), return; end
    note = '';
    if ~isempty(varargin), note = sprintf(varargin{:}); end
    mmscore.adapt.catchLog(['od2b:' id], note);
end
