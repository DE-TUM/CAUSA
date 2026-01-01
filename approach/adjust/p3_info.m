function rec = p3_info(sc, t)
%P3_INFO  Baseline facts for one RQ3 task (EVAL_DEFINITIONS_ARM2 0): the
%   element's xi-instance with column owners (for the LPs), R_e (owners of
%   e's columns: path or coupling row), the path set (root sources among e's
%   ancestors), and per source: centre c_s, own half-width hw(s) (the module's
%   D of the root, its own rows included), model, a_e(s), L1 coefficient mass.
    S = mmscore.state.compute(sc);
    e = mmscore.state.of(S, t.element);
    rec = struct('task', t.id, 'element', t.element, 'D_status', e.D_status, 'D', e.D);
    if ~strcmp(e.D_status, 'ok'), return; end
    sys = mmscore.state.system(S, t.element);
    used = find(sys.g ~= 0 | any(sys.R ~= 0, 1));
    own = sys.owner(used); g = sys.g(used);
    isLam = startsWith(own, 'lambda:');
    R_e = unique(own(~isLam & ~cellfun(@isempty, own)), 'sorted');
    tgt = t.element; if ~isempty(e.passthrough_of), tgt = e.passthrough_of; end
    et = mmscore.state.of(S, tgt);
    path = {};
    for j = 1:numel(et.anc)
        if strcmp(mmscore.state.of(S, et.anc{j}).kind, 'root_band'), path{end+1} = et.anc{j}; end %#ok<AGROW>
    end
    A = mmscore.state.attribution(S, tgt);
    U = sc.uncertainties;
    src = struct('name', {}, 'c', {}, 'hw', {}, 'model', {}, 'a', {}, 'L1', {});
    for j = 1:numel(R_e)
        i = find(strcmp(sc.symbols, R_e{j}), 1);
        u = find([U.global_row] == i, 1);
        s = mmscore.state.of(S, R_e{j});
        k = find(strcmp(A.sources, R_e{j}), 1); a = 0; if ~isempty(k), a = A.a(k); end
        src(end+1) = struct('name', R_e{j}, 'c', U(u).Z.c(i), 'hw', (s.D(2) - s.D(1)) / 2, ...
            'model', sc.model_defs(U(u).model_index).id, 'a', a, 'L1', sum(abs(g(strcmp(own, R_e{j}))))); %#ok<AGROW>
    end
    Rr = arrayfun(@(r) sys.R(r, used), 1:size(sys.R, 1), 'UniformOutput', false);
    rec.sys = struct('c', sys.k, 'g', g, 'R', {Rr}, 'rhs', sys.rhs(:)', 'origin', {sys.origin(:)'}, 'owner', {own});
    rec.R_e = R_e; rec.path = path; rec.sources = src;
    rec.a_lambda = A.a_lambda; rec.L1_lambda = sum(abs(g(isLam)));
    rec.r_e = (e.D(2) - e.D(1)) / 2;
    if any(isLam), rec.lambda_split = lambda_split(S, et, own(isLam)); end   % A6; absent otherwise
end

function L = lambda_split(S, et, owners)
%LAMBDA_SPLIT  Amendment A6 (docs/amendments/A6.md): per remainder column, the split of its
%   factor into w (the raw remainder half-width over the input hull, round-to-nearest) and
%   the padding c = factor - w (tau*M, and for min/max the oiv outward rounding), with the
%   root sources upstream of the relation (its inputs and their ancestors). Read-only.
%   A8 adds per relation: class ('T' Taylor model order 1, 'M' min/max secant), the expression
%   and input names/centres (for the kink), and per input its delivered half-width split by
%   owner block (p3_input_blocks).
    L = struct('owner', {}, 'relation', {}, 'method', {}, 'factor', {}, 'w', {}, 'M', {}, ...
               'delta', {}, 'oiv_round', {}, 'upstream', {}, 'split_ok', {}, ...
               'class', {}, 'expr_safe', {}, 'in_safe', {}, 'centre', {}, 'inputs', {}, 'blocks', {});
    for j = 1:numel(owners)
        key = owners{j}(numel('lambda:') + 1:end);
        k = find(strcmp({et.lambda.eq_key}, key), 1);
        tm = et.lambda(k);
        rn = tm.rem_nearest; ok = all(isfinite(rn));
        M = abs(tm.g_c) + sum(abs(tm.coef)) + max(abs(tm.rem_raw));
        up = {};
        for u = tm.inputs
            s = mmscore.state.of(S, u{1});
            cand = [u, s.anc];
            for c = cand
                if strcmp(mmscore.state.of(S, c{1}).kind, 'root_band'), up{end+1} = c{1}; end %#ok<AGROW>
            end
        end
        w = NaN; orr = NaN;
        if ok, w = (rn(2) - rn(1)) / 2; orr = max(rn(1) - tm.rem_raw(1), tm.rem_raw(2) - rn(2)); end
        cls = 'T'; if ~isempty(regexp(tm.expr_safe, '(?<![A-Za-z0-9_])(min|max)\s*\(', 'once')), cls = 'M'; end
        blk = cellfun(@(u) p3_input_blocks(S, u), tm.inputs, 'UniformOutput', false);
        L(end+1) = struct('owner', owners{j}, 'relation', key, 'method', tm.method, 'factor', tm.factor, ...
            'w', w, 'M', M, 'delta', tm.tau * M, 'oiv_round', orr, 'upstream', {unique(up, 'sorted')}, ...
            'split_ok', ok, 'class', cls, 'expr_safe', tm.expr_safe, 'in_safe', {tm.in_safe}, ...
            'centre', tm.centre, 'inputs', {tm.inputs}, 'blocks', {blk}); %#ok<AGROW>
    end
end
