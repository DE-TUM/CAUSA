function sys = system(S, symbol)
%SYSTEM  The xi-space instance of an element's D_e (S8): objective g*xi + k,
%   rows R xi = rhs, |xi| <= 1, and the owner of every column (a source symbol,
%   or 'lambda:<equation key>' for the reserved block). origin tags every row of R:
%   'equation' (a joint-equation row on generator coefficients), 'correlation' (a
%   declared correlation, factor space) or 'own' (a source's own declared rows).
    i = find(strcmp(S.symbols, symbol), 1);
    e = S.el(i);
    if ~strcmp(e.D_status, 'ok')
        error('mmscore:state:undefined', 'D of "%s" is %s', symbol, e.D_status);
    end
    if ~isempty(e.passthrough_of)
        i = find(strcmp(S.symbols, e.passthrough_of), 1);
    end
    f = S.form(i);
    R = vertcat(S.extraR{[S.anc{i}, i]});
    rhs = vertcat(S.extraRhs{[S.anc{i}, i]});
    if isempty(R), R = zeros(0, S.P); rhs = zeros(0, 1); end
    origin = repmat({'equation'}, size(R, 1), 1);
    R = [R; S.corrA, zeros(size(S.corrA, 1), S.P - S.P_src)];
    rhs = [rhs; S.corrb];
    origin = [origin; repmat({'correlation'}, size(S.corrA, 1), 1)];
    used = find(f.g ~= 0 | any(R ~= 0, 1));
    for s = 1:numel(S.symbols)
        if isempty(S.Aown{s}) || ~any(ismember(S.Gcols{s}, used)), continue; end
        blk = zeros(size(S.Aown{s}, 1), S.P); blk(:, S.Gcols{s}) = S.Aown{s};
        R = [R; blk]; rhs = [rhs; S.bown{s}]; %#ok<AGROW>
        origin = [origin; repmat({'own'}, size(blk, 1), 1)]; %#ok<AGROW>
    end
    keep = any(R ~= 0, 2);
    sys = struct('g', full(f.g), 'k', f.k, 'R', R(keep, :), 'rhs', rhs(keep), ...
                 'owner', {S.owner}, 'origin', {origin(keep)});
end
