"""Assemble the RQ3 subject run (out/subjects/<tag>_{plan.json,runs.jsonl}) into
out/rq3_arm1.csv, out/rq3_arm2.csv and a summary on stdout.
resolved      : r_e' <= eps in floats (no tolerance; user text)
resolved_rule : the same or within the PREREG 3 comparison rule (EVAL_DEFINITIONS 2; D3)"""
import csv
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('P3_OUT') or os.path.join(HERE, 'out')   # outputs may live outside the code checkout


def prov_header():
    """Form H stamp (docs/PROVENANCE.md, Provenance stamps) for this Python-derived file: the code commit
    of this generator; the core is not involved (n/a). Row stamps (code_commit) name
    the MATLAB runs the numbers come from."""
    import datetime
    import platform
    import subprocess
    g = lambda *a: subprocess.run(['git', '-C', HERE, *a], capture_output=True, text=True).stdout.strip()
    sha = g('rev-parse', '--short=12', 'HEAD') or 'no-git'   # a plain copy without .git (the unpacked zip)
    dirty = ' (DIRTY WORKING TREE)' if g('status', '--porcelain', '--', '.', ':(exclude)out') else ''
    return '# provenance analysis=%s%s core=n/a declared=n/a python=%s at=%s generator=eval_fix/phase3_build/p3_report.py\n' % (
        sha, dirty, platform.python_version(), datetime.datetime.now().isoformat(timespec='seconds'))


def near(x, y):
    return abs(x - y) <= 1e-9 * max(1.0, abs(y)) and abs(x - y) <= 1e-6 * max(abs(x), abs(y)) + 1e-15


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def res_rule(v, b):
    return int(v is not None and (v <= b or near(v, b)))


V21 = ('brake_caliper', 'wind_turbine', 'robot_welding', 'water_process', 'deltaiot')


def _tasks(doc):
    return doc['tasks'] if isinstance(doc, dict) else doc


def _first(path):
    """The first data row of a jsonl file (the stamp line is skipped)."""
    for line in open(path, encoding='utf-8'):
        if not line.startswith('#'):
            return json.loads(line)


def load():
    """One item per element; an '<tag>_exh' resume replaces the element's capped
    exhaustive result (its prior sizes and propagations are carried in it)."""
    items = []
    SUB = os.environ.get('P3_SUB', 'subjects')         # v2.1 queue: one plan file holding several tasks
    for pf in sorted(glob.glob(os.path.join(OUT, SUB, '*_plan.json'))):
        tag = os.path.basename(pf)[:-len('_plan.json')]
        if tag.endswith('_exh') or tag.endswith('_coefA2'):
            continue
        rf = os.path.join(OUT, SUB, tag + '_runs.jsonl')
        if not os.path.exists(rf):
            continue
        tasks = _tasks(json.load(open(pf)))
        if len(tasks) > 1:
            runs = {}
            for line in open(rf, encoding='utf-8'):
                if not line.startswith('#'):
                    x = json.loads(line); runs[x['task']] = x
            items += [(p, runs[p['id']]) for p in tasks if p['id'] in runs]
            continue
        p = tasks[0]
        r = _first(rf)
        xf = os.path.join(OUT, 'subjects', tag + '_exh_runs.jsonl')
        if os.path.exists(xf):
            x = _first(xf)
            r['exhaustive_capped'] = r['exhaustive']
            r['exhaustive'] = x['exhaustive']
            r['propagations'] += x['propagations']
        cf = os.path.join(OUT, 'subjects', tag + '_coefA2_runs.jsonl')
        if os.path.exists(cf):                           # amendment A2 re-run replaces coef-joint
            c = _first(cf)
            pc = _tasks(json.load(open(os.path.join(OUT, 'subjects', tag + '_coefA2_plan.json'))))[0]
            r['coef_joint_preA2'] = r['coef_joint']
            r['coef_joint'] = c['coef_joint']; p['coef_joint'] = pc['coef_joint']
            r['propagations'] += c['propagations']
        items.append((p, r))
    return items


def main():
    a1, a2 = [], []
    fall = {}
    for p, r in load():
        tid = p['id']
        subj = tid.split('/')[1] if tid.startswith('v2/') else tid.split('/')[0]
        if r.get('status') == 'element_undefined':
            continue
        b = r['bound']
        rem = {x['source']: x for x in L(r['removal'])}
        base = dict(task=tid, code_commit=r.get('code_commit'), corpus_status=('superseded by v2.1' if any(d in tid for d in V21) else 'stands for v2.1'),
                    element=p['element'], kind=p['kind'], bound=b, baseline=r['baseline'],
                    n_R_e=len(L(p['R_e'])), n_path=len(L(p['path'])), n_coupling_only=len(L(p['coupling_only'])),
                    lambda_held=p['lambda_held'])
        # ---------------- arm 1
        eb = r['baseline'] - b                           # excess before (EVAL_DEFINITIONS 4)

        def share(v):
            # signed, never clipped; undefined when there is no excess or no value
            if v is None or eb <= 0 or v != v:
                return None
            return (eb - (v - b)) / eb

        def mean_share(ch):
            sh = [share(rem[s]['value']) for s in ch]
            return None if any(x is None for x in sh) else sum(sh) / len(sh)
        for strat in ('causa', 'affine'):
            ch = L(p[strat])
            vals = [rem[s]['value'] for s in ch]
            a1.append(dict(base, strategy=strat, choice=' '.join(ch), ties=len(ch),
                           r_after=sum(vals) / len(vals), resolved=sum(rem[s]['resolved'] for s in ch) / len(ch),
                           resolved_rule=sum(res_rule(rem[s]['value'], b) for s in ch) / len(ch),
                           expected_share=mean_share(ch), status='ok'))
        # impact analysis (user, 2026-10-01): it identifies the reachable sources R_e but not
        # their magnitudes, so the choice is uniform over R_e; the exact expectation over
        # every reachable source, each removal re-propagated
        ch = L(p['R_e'])
        vals = [rem[s]['value'] for s in ch]
        a1.append(dict(base, strategy='impact_analysis_uniform', choice=' '.join(ch), ties=len(ch),
                       r_after=sum(vals) / len(vals), resolved=sum(rem[s]['resolved'] for s in ch) / len(ch),
                       resolved_rule=sum(res_rule(rem[s]['value'], b) for s in ch) / len(ch),
                       expected_share=mean_share(ch), status='ok'))
        lb = p['largest_band']
        if lb['status'] == 'ok':
            v = rem[lb['choice']]['value']
            a1.append(dict(base, strategy='largest_band', choice=lb['choice'], ties=1, r_after=v,
                           resolved=int(v <= b), resolved_rule=res_rule(v, b), expected_share=share(v), status='ok'))
        else:
            a1.append(dict(base, strategy='largest_band', status=lb['status'],
                           choice='zero centre: ' + ' '.join(L(p['zero_centre']))))
        lbe = p['largest_band_evaldefs']
        v = rem[lbe['choice']]['value']
        a1.append(dict(base, strategy='largest_band_EVALDEFS1', choice=lbe['choice'], ties=1, r_after=v,
                       resolved=int(v <= b), resolved_rule=res_rule(v, b), expected_share=share(v),
                       status='flagged ' + ' '.join(L(lbe['flagged'])) if L(lbe['flagged']) else 'ok'))
        for s in L(r['causa_secondary']):
            a1.append(dict(base, strategy='causa_secondary', choice=s['source'], status=s['status'],
                           k=s.get('k'), r_after=s.get('value'), resolved=s.get('resolved'),
                           resolved_rule=res_rule(s.get('value'), b) if s.get('value') is not None else None,
                           rhat=s.get('rhat')))
        # ---------------- arm 2
        cj, pc = r['causa_joint'], p['causa_joint']
        fall.setdefault(subj, [0, 0, 0, 0])
        if pc.get('candidate'):
            fall[subj][1] += 1
            fall[subj][0] += pc.get('candidate', '').startswith('C2')
        for s2 in L(p.get('causa_secondary')):
            if s2.get('candidate'):
                fall[subj][3] += 1
                fall[subj][2] += s2['candidate'].startswith('C2')
        row = dict(base, strategy='causa_joint', status=cj['status'], candidate=pc.get('candidate'),
                   lps=pc.get('lps'))
        if cj['status'] == 'ok':
            row.update(r_after=cj['value'], resolved=int(cj['resolved']), resolved_rule=res_rule(cj['value'], b),
                       cut=cj['cut'], revised=cj['revised'], models=cj['models'], rhat=cj.get('rhat'),
                       readback_equal=cj.get('readback_equal'), r_minus_rhat=cj.get('value_minus_rhat'),
                       sum_k=pc.get('sum_k'), sum_k_ub=pc.get('sum_k_upper_bound'), gap=pc.get('gap'))
        a2.append(row)
        co = r['coef_joint']
        pco = p['coef_joint']
        row = dict(base, strategy='coef_joint', status=co['status'], lps=pco.get('lps'), candidate=pco.get('candidate'),
                   sum_k=pco.get('sum_k'), sum_k_opt=pco.get('sum_k_optimum_exact'), gap=pco.get('gap'),
                   verified_rhat=pco.get('verified_rhat'), rounding_loss=pco.get('rounding_loss'))
        if co['status'] == 'ok':
            row.update(r_after=co['value'], resolved=int(co['resolved']), resolved_rule=res_rule(co['value'], b),
                       cut=co['cut'], revised=co['revised'], models=co['models'])
        a2.append(row)
        ta = r['tighten_all']
        nR = len(L(p['R_e']))
        row = dict(base, strategy='tighten_all', status=ta['status'], monotone=ta.get('monotone'))
        if 'f_lo' in ta:
            row.update(f=ta['f_lo'], resolution=ta['resolution'], r_after=ta['value_at_lo'],
                       resolved=int(ta['value_at_lo'] <= b), resolved_rule=res_rule(ta['value_at_lo'], b),
                       cut=nR * (1 - ta['f_lo']), revised=nR if ta['f_lo'] < 1 else 0,
                       models=len(set(p['models'][s] for s in L(p['R_e']))))
        else:
            row.update(grid_values=' '.join('%.6g' % v for v in L(ta.get('grid_values'))))
        a2.append(row)
        ex = r['exhaustive']
        a2.append(dict(base, strategy='exhaustive', status=ex['status'], size=ex.get('size'),
                       resumed_from=ex.get('resumed_from'), worst_case_props=ex.get('worst_case_props'),
                       worst_case_over_2h=ex.get('worst_case_over_2h'),
                       subsets=' | '.join(' '.join(L(s)) for s in L(ex.get('subsets'))),
                       sizes_completed=ex.get('sizes_completed'), propagations=ex.get('props'),
                       cut=ex.get('size') if ex['status'] == 'ok' else None))
        g = r['greedy']
        row = dict(base, strategy='greedy_largest_band', status=g['status'])
        if 'value' in g:
            row.update(r_after=g['value'], resolved=int(g['resolved']), resolved_rule=res_rule(g['value'], b),
                       cut=g['cut'], revised=g['revised'], models=g['models'], last=g['last'],
                       k_last=g['bisect']['f_lo'], removed=' '.join(L(g['removed'])))
        a2.append(row)
        gc = r.get('greedy_contrib')                      # A5: greedy by contribution (own propagation count)
        if gc is not None:
            row = dict(base, strategy='greedy_contrib', status=gc['status'], propagations=gc.get('propagations'))
            if 'value' in gc:
                row.update(r_after=gc['value'], resolved=int(gc['resolved']), resolved_rule=res_rule(gc['value'], b),
                           cut=gc['cut'], revised=gc['revised'], models=gc['models'], last=gc['last'],
                           k_last=gc['bisect']['f_lo'], removed=' '.join(L(gc['removed'])))
            a2.append(row)
        a2.append(dict(base, strategy='(propagations, all strategies)', propagations=r['propagations']))
    for name, rows in (('rq3_arm1.csv', a1), ('rq3_arm2.csv', a2)):
        keys = []
        for x in rows:
            keys += [k for k in x if k not in keys]
        with open(os.path.join(OUT, name), 'w', newline='', encoding='utf-8') as f:
            f.write(prov_header())
            w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(rows)
    print('C2 fallback per subject: CAUSA-joint fired/solved, secondary fired/solved')
    for s, (n2, n, m2, m) in sorted(fall.items()):
        print('  %-16s %d / %d    %d / %d' % (s, n2, n, m2, m))
    print('elements: %d' % len(set(x['task'] for x in a2)))


if __name__ == '__main__':
    main()
