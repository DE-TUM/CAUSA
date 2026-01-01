function ids = freshIds(n, reset_to)
%MMSCORE.ADAPT.FRESHIDS  Allocate factor ids for genuinely NEW generator columns.
%
%   ids = MMSCORE.ADAPT.FRESHIDS(N)            allocate N new ids
%   MMSCORE.ADAPT.FRESHIDS([], FIRST)          reset the counter to FIRST
%
%   Factor ids are minted once per root factor at scenario build
%   (load_mms_scenario), where they are the generator's GLOBAL COLUMN INDEX.
%   Only two operations create columns after that -- andSelective's slack and
%   inflateRemainder's remainder -- and those columns are new factors, so they
%   need ids that cannot collide with the build-time range. runScenario resets
%   the counter past the build-time maximum at the start of every run, which
%   also makes a run reproducible rather than dependent on process history.
%
%   This is the ONLY place ids are created after build. mmscore.adapt.toCZ used
%   to mint on every call, which made one physical factor reaching two models
%   look like two independent factors (see eval_fix/COLUMN_STABILITY_AUDIT.md).

    persistent nextid
    if nargin >= 2 && ~isempty(reset_to)
        nextid = reset_to;
    end
    if isempty(nextid)
        nextid = 1;
    end
    if nargin < 1 || isempty(n) || n <= 0
        ids = zeros(1, 0);
        return;
    end
    ids = nextid:(nextid + n - 1);
    nextid = nextid + n;
end
