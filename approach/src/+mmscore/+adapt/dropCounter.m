function out = dropCounter(n, dims)
%MMSCORE.ADAPT.DROPCOUNTER  Count zero-column DROP events, to keep the
%   invariance check from being vacuous.
%
%   mmscore.adapt.dropCounter(N, DIMS)  record one event that dropped N columns
%   out = mmscore.adapt.dropCounter()   return [events, columns] and RESET
%
%   Bit-identity between MMSCORE_DROP_ZERO_COLS=1 and =0 is evidence only for
%   runs where the old path actually dropped something. If no column was ever
%   dropped, the two settings did the same work and the comparison says nothing
%   about the fix. This counter makes that distinguishable instead of assumed.
%
%   When MMSCORE_CATCH_LOG is set, each event is also written there with the
%   declared dimensions involved, so events can be mapped back to elements.

    persistent nev ncol
    if isempty(nev), nev = 0; ncol = 0; end
    if nargin == 0
        out = [nev, ncol];
        nev = 0; ncol = 0;
        return;
    end
    nev = nev + 1;
    ncol = ncol + n;
    out = [nev, ncol];
    if nargin >= 2 && ~isempty(getenv('MMSCORE_CATCH_LOG'))
        mmscore.adapt.catchLog('andSelective/dropped-cols', struct( ...
            'note', sprintf('dropped %d column(s), declared dims %s', ...
                            n, mat2str(dims(:)'))));
    end
end
