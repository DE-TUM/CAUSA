function run_md(causaRoot, here)
%RUN_MD  Additional-determining-relation fixtures: for each case, CAUSA's exported system of e (p3_info: c, g,
%   rows R with origin, rhs, owners), the baseline half-width of e, and the renewed propagation of e under the case's
%   revision (p3_revise + p3_measure, the harness's re-propagation). Writes HERE/md_out.jsonl; the counterfactual and
%   the Proposition 1 verdict are computed from it in Python (eval_md.py).
    cd(causaRoot); run(fullfile(causaRoot, 'startup.m'));
    addpath(fullfile(causaRoot, 'approach', 'adjust'));
    C = jsondecode(fileread(fullfile(here, 'cases.json'))); if isstruct(C), C = num2cell(C); end
    f = fopen(fullfile(here, 'md_out.jsonl'), 'w');
    for i = 1:numel(C)
        c = C{i};
        sc = load_mms_scenario(fullfile(here, c.file), c.sid);
        t = struct('id', c.id, 'element', 'e', 'kind', 'mag', 'eps', 1);
        rec = p3_info(sc, t);
        names = fieldnames(c.k)'; kv = cellfun(@(n) c.k.(n), names);
        base = p3_measure(sc, 'e', 'mag');
        Sv = mmscore.state.compute(sc); v = mmscore.state.of(Sv, 'v');
        sr = p3_revise(sc, names, kv);
        renewed = p3_measure(sr, 'e', 'mag');
        Sr = mmscore.state.compute(sr); vr = mmscore.state.of(Sr, 'v'); er = mmscore.state.of(Sr, 'e');
        out = struct('id', c.id, 'k', c.k, 'rec', rec, 'baseline_hw', base, 'renewed_hw', renewed, ...
                     'v_D', v.D, 'v_D_renewed', vr.D, 'e_D_renewed', er.D);
        fprintf(f, '%s\n', jsonencode(out, 'ConvertInfAndNaN', true));
        fprintf('%s: baseline %.12g renewed %.12g\n', c.id, base, renewed);
    end
    fclose(f);
end
