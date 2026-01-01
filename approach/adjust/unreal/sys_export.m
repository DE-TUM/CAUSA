function sys_export(outDir, tag, paths, ids, labels)
%SYS_EXPORT  The unrealizability input per element (DESIGN_UNREAL.md): the
%   xi-space instance of mmscore.state.system with the column owners, plus the
%   module's D_e, r_e, a_e(s), a_e(lambda) (precondition 2) and the element's
%   value-limit rule edges (op, bound, the bound's D when it has width 0).
%   One JSON line per element with D ok, into <outDir>/<tag>_sys.jsonl. Additive.
    fn = fullfile(outDir, [tag '_sys.jsonl']);
    stamp_new(fn);                                  % form-H stamp
    for p = 1:numel(paths)
        sc = load_mms_scenario(paths{p}, ids{p});
        S = mmscore.state.compute(sc);
        lim = struct('el', {}, 'op', {}, 'bound', {});
        for r = 1:numel(sc.relations)
            rel = sc.relations(r);
            if any(strcmp(rel.operator, {'<=', '>='}))
                lim(end+1) = struct('el', rel.source_symbol, 'op', rel.operator, 'bound', rel.target_symbol); %#ok<AGROW>
            end
        end
        for i = 1:numel(S.el)
            e = S.el(i);
            if ~strcmp(e.D_status, 'ok'), continue; end
            sys = mmscore.state.system(S, e.symbol);
            used = find(sys.g ~= 0 | any(sys.R ~= 0, 1));
            Rr = arrayfun(@(r) sys.R(r, used), 1:size(sys.R, 1), 'UniformOutput', false);
            L = {};
            for q = find(strcmp({lim.el}, e.symbol))
                b = mmscore.state.of(S, lim(q).bound);
                bv = NaN;
                if strcmp(b.D_status, 'ok') && b.D(1) == b.D(2), bv = b.D(1); end
                L{end+1} = struct('op', lim(q).op, 'bound', lim(q).bound, 'value', bv); %#ok<AGROW>
            end
            a = struct('sources', {{}}, 'a', [], 'a_lambda', NaN, 'r_e', NaN);
            if strcmp(e.kind, 'target')
                try, a = mmscore.state.attribution(S, e.symbol); catch, end
            end
            rec = struct('label', labels{p}, 'element', e.symbol, 'kind', e.kind, ...
                'passthrough_of', e.passthrough_of, 'c', sys.k, 'g', sys.g(used), 'R', {Rr}, ...
                'rhs', sys.rhs(:)', 'origin', {sys.origin(:)'}, 'owner', {sys.owner(used)}, 'D', e.D, ...
                'a_sources', {a.sources}, 'a', a.a, 'a_lambda', a.a_lambda, 'r_e', a.r_e, 'limits', {L});
            f = fopen(fn, 'a'); fprintf(f, '%s\n', jsonencode(rec, 'ConvertInfAndNaN', true)); fclose(f);
        end
    end
end
