"""Amendment A4/A4b: Proposition 1 (merged condition (i), A4b) applied to every reported verdict.

The origin-tagged exports come from prop1_export.m. They are first checked equal to the
exports the verdicts were computed from: g, c, R, rhs and owner must be identical.

Verdicts checked:
- RQ3 (plan + runs per set). Each is checked at its own k: every arm-1 removal (k_s = 0), the
  CAUSA secondary, CAUSA-joint, coefficient-joint, tighten-all (f on R_e), greedy (removed at
  0, last at f) and every minimal exhaustive subset (at 0).
- Unrealizability (rules and joint CSVs per k_min run).
  - realizable: checked at its witness k.
  - unrealizable: the box check (prop1.check_box) with the run's k_min on every source.
  - not_decided: unchanged.
- U/M fixtures. Their state gives Xi = {A xi = b} directly and carries no origin. Its rows are
  declared rows of the fixture state, so they are classified 'fixture_declared' and counted as
  factor space (A4 addendum).

A failing row makes the verdict undecided_architecture.

Outputs (form-H stamped, to $P3_OUT):
- prop1_rows.csv: per subject, the rows by origin over the checked elements;
- prop1_rows_by_element.csv;
- prop1_verdicts.csv: every verdict, before and after;
- prop1_diff.csv: only the verdicts that change.

usage: python prop1_audit.py <config.json>
  config: {"sys_new": [...], "sys_old": [...], "info_old": [...], "rq3": [[plan, runs], ...],
           "unreal": [{"rules": csv, "joint": csv, "kmin": float, "set": name}, ...],
           "um_fixtures": {"rules": csv, "joint": csv, "dir": [U dir, M dir]}}
"""
import csv
import glob
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eval', 'common'))
sys.path.insert(0, HERE)
import prop1  # noqa: E402
from prov import nocomment, stamp_line  # noqa: E402

OUT = os.environ.get('P3_OUT') or os.path.join(HERE, 'out')
FACTOR = prop1.FACTOR_SPACE + ('fixture_declared',)
prop1.FACTOR_SPACE = FACTOR


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def load_sys(files):
    by = {}
    for f in files:
        for line in nocomment(open(f, encoding='utf-8')):
            if line.strip():
                r = json.loads(line); by[(r['label'], r['element'])] = r
    return by


def same(a, b):
    return all(json.dumps(a.get(k), sort_keys=True) == json.dumps(b.get(k), sort_keys=True)
               for k in ('c', 'g', 'R', 'rhs', 'owner'))


def label_of(task):
    if task.startswith('cocome') or task == 'Q06_cocome':
        return 'cocome'
    if task.startswith('v2/') or task.startswith('v21/'):
        return '/'.join(task.split('/')[:2])
    return task                                          # a Q fixture: its own label


def tasks_of(planf):
    d = json.load(open(planf, encoding='utf-8'))
    T = d['tasks'] if isinstance(d, dict) and 'tasks' in d else d
    return T if isinstance(T, list) else [T]


def runs_of(runsf):
    out = {}
    for line in nocomment(open(runsf, encoding='utf-8')):
        if line.strip():
            r = json.loads(line); out[r['task']] = r
    return out


def rq3_revisions(p, r):
    """Yield (strategy, verdict_before, k) for one task."""
    R_e = L(p.get('R_e'))
    for x in L(r.get('removal')):
        yield 'removal:' + x['source'], 'resolved' if x['resolved'] else 'not_resolved', {x['source']: 0.0}
    for x in L(r.get('causa_secondary')):
        if x.get('status') == 'ok':
            yield 'causa_secondary:' + x['source'], 'ok', {x['source']: x['k']}
    for s in ('causa_joint', 'coef_joint'):
        x = r.get(s) or {}
        if x.get('status') == 'ok':
            yield s, 'ok', dict(x['k'])
    ta = r.get('tighten_all') or {}
    if 'f_lo' in ta:
        yield 'tighten_all', ta.get('status'), {s: ta['f_lo'] for s in R_e}
    g = r.get('greedy') or {}
    if g.get('status') == 'ok':
        k = {s: 0.0 for s in L(g.get('removed'))}
        if g.get('last') and 'f_lo' in (g.get('bisect') or {}):
            k[g['last']] = g['bisect']['f_lo']
        yield 'greedy_largest_band', 'ok', k
    ex = r.get('exhaustive') or {}
    if ex.get('status') == 'ok':
        for sub in L(ex.get('subsets')):
            sub = L(sub)
            yield 'exhaustive:' + ' '.join(sub), 'ok', {s: 0.0 for s in sub}


def witness(txt):
    return {a.split('=')[0]: float(a.split('=')[1]) for a in (txt or '').split() if '=' in a}


def um_sys(fdirs):
    out = {}
    for d in fdirs:
        for f in sorted(glob.glob(os.path.join(d, '*.json'))):
            x = json.load(open(f, encoding='utf-8')); st = x['state']
            own = [c['owner'] for c in st['columns']]
            A = st.get('A') or []
            for name, e in st['elements'].items():
                out[(x['id'], name)] = dict(label=x['id'], element=name, owner=own, R=A, rhs=L(st.get('b')),
                                            origin=['fixture_declared'] * len(A), k_min=x.get('k_min', {}))
    return out


def main(cfg):
    C = json.load(open(cfg, encoding='utf-8'))
    new = load_sys(C['sys_new'])
    old = load_sys(C['sys_old'])
    mism = [k for k in old if k in new and not same(old[k], new[k])]
    missing = [k for k in old if k not in new]
    for f in C.get('info_old', []):                      # the RQ3 plans' own xi-instances (p3_info)
        for line in nocomment(open(f, encoding='utf-8')):
            if line.strip():
                r = json.loads(line)
                if r.get('D_status') != 'ok':
                    continue
                key = (label_of(r['task']), r['element'])
                if key not in new:
                    missing.append(key)
                elif not same(r['sys'], new[key]):
                    mism.append(key)
    print('export check: %d old records + RQ3 info, %d mismatched, %d missing in new' % (len(old), len(mism), len(missing)))
    if mism or missing:
        raise SystemExit('origin export differs from the verdicts\' export: %s' % mism[:5])
    um = um_sys(C['um_fixtures']['dir'])
    checked = defaultdict(set)                           # subject -> elements
    V = []

    def verdict(src, subject, element, what, before, k=None, k_min=None, rec=None):
        rec = rec or new.get((subject, element))
        if rec is None:
            V.append(dict(source=src, subject=subject, element=element, verdict=what, before=before,
                          prop1_ii='no_record', after=before, failing='')); return
        checked[subject].add(element)
        if before in ('not_decided', 'undecided', 'excluded', 'undecided_architecture', 'no_certificate',
                      'element_undefined'):
            fail, mode = [], 'unchanged'
        elif k_min is not None:
            fail, mode = prop1.check_box(rec, k_min), 'box'
        else:
            fail, mode = prop1.check_revision(rec, k), 'revision'
        V.append(dict(source=src, subject=subject, element=element, verdict=what, before=before, mode=mode,
                      prop1_ii=('not_applicable' if mode == 'unchanged' else 'fail' if fail else 'pass'), after='undecided_architecture' if fail else before,
                      failing=json.dumps(fail) if fail else '',
                      has_k0=int(k is not None and k_min is None and any(float(v) == 0 for v in k.values()))))
    # ---- RQ3
    for planf, runsf in C['rq3']:
        R = runs_of(runsf)
        for p in tasks_of(planf):
            r = R.get(p['id'])
            if r is None or r.get('status') == 'element_undefined':
                continue
            for strat, before, k in rq3_revisions(p, r):
                verdict(os.path.basename(runsf), label_of(p['id']), p['element'], p['id'] + ' ' + strat, before, k=k)
    # ---- unrealizability (module subjects)
    for u in C['unreal']:
        rules = list(csv.DictReader(nocomment(open(u['rules'], encoding='utf-8'))))
        el = {(x['label'], x['rule']): x['element'] for x in rules}
        srcs = defaultdict(set)
        for (lab, e) in new:
            for o in L(new[(lab, e)]['owner']):
                if not prop1.is_lambda(o):
                    srcs[lab].add(o)
        for x in rules:
            km = {s: u['kmin'] for s in srcs[x['label']]}
            verdict(os.path.basename(u['rules']), x['label'], x['element'], x['rule'], x['outcome'],
                    k=witness(x['witness']), k_min=km if x['outcome'] == 'unrealizable' else None)
        for x in csv.DictReader(nocomment(open(u['joint'], encoding='utf-8'))):
            km = {s: u['kmin'] for s in srcs[x['label']]}
            for rule in x['rules'].split():
                if (x['label'], rule) in el:
                    verdict(os.path.basename(u['joint']), x['label'], el[(x['label'], rule)],
                            'joint[%s] %s' % (x['rules'], rule), x['outcome'], k=witness(x['witness']),
                            k_min=km if x['outcome'] == 'unrealizable' else None)
    # ---- U/M fixtures (fixture state rows: no origin, declared)
    F = C['um_fixtures']
    rules = list(csv.DictReader(nocomment(open(F['rules'], encoding='utf-8'))))
    el = {(x['label'], x['rule']): x['element'] for x in rules}
    for x in rules:
        rec = um.get((x['label'], x['element']))
        if rec is None:
            continue
        own = {o for o in rec['owner'] if not prop1.is_lambda(o)}
        km = {s: rec['k_min'].get(s, 0.0) for s in own}
        verdict(os.path.basename(F['rules']), x['label'], x['element'], x['rule'], x['outcome'],
                k=witness(x['witness']), k_min=km if x['outcome'] == 'unrealizable' else None, rec=rec)
        new.setdefault((x['label'], x['element']), rec)
    for x in csv.DictReader(nocomment(open(F['joint'], encoding='utf-8'))):
        for rule in x['rules'].split():
            rec = um.get((x['label'], el.get((x['label'], rule))))
            if rec is None:
                continue
            own = {o for o in rec['owner'] if not prop1.is_lambda(o)}
            km = {s: rec['k_min'].get(s, 0.0) for s in own}
            verdict(os.path.basename(F['joint']), x['label'], rec['element'], 'joint[%s] %s' % (x['rules'], rule),
                    x['outcome'], k=witness(x['witness']), k_min=km if x['outcome'] == 'unrealizable' else None, rec=rec)
    # ---- row counts by origin
    per_el, per_sub = [], []
    for subj in sorted(checked):
        tot = defaultdict(int)
        for e in sorted(checked[subj]):
            cl = prop1.classify(new[(subj, e)])
            row = dict(subject=subj, element=e, rows=len(cl))
            for o in ('own', 'correlation', 'equation', 'fixture_declared'):
                row[o] = sum(1 for c in cl if c['origin'] == o)
            row['multi_source_rows'] = sum(1 for c in cl if len(c['sources']) > 1)
            row['multi_source_equation_rows'] = sum(1 for c in cl if c['origin'] == 'equation' and len(c['sources']) > 1)
            row['equation_rows_rhs_nonzero'] = sum(1 for c in cl if c['origin'] == 'equation' and c['rhs'] != 0)
            per_el.append(row)
            for kk, v in row.items():
                if kk not in ('subject', 'element'):
                    tot[kk] += v
        per_sub.append(dict(subject=subj, corpus=('CoCoME' if subj == 'cocome' else 'corpus_v2' if subj.startswith('v2/')
                                                  else 'corpus_v2.1' if subj.startswith('v21/') else 'fixture'),
                            elements_checked=len(checked[subj]), **tot))
    diff = [v for v in V if v['after'] != v['before']]
    srcs_ = C['sys_new']
    for name, data in (('prop1_rows.csv', per_sub), ('prop1_rows_by_element.csv', per_el),
                       ('prop1_verdicts.csv', V), ('prop1_diff.csv', diff)):
        keys = []
        for x in data:
            keys += [k for k in x if k not in keys]
        with open(os.path.join(OUT, name), 'w', newline='', encoding='utf-8') as fh:
            fh.write(stamp_line(srcs_, 'eval_fix/phase3_build/prop1_audit.py'))
            if keys:
                w = csv.DictWriter(fh, keys); w.writeheader(); w.writerows(data)
    for s in per_sub:
        print(s)
    cnt = defaultdict(int)
    for v in V:
        cnt[(v.get('mode', ''), v['prop1_ii'])] += 1
    print('verdicts:', len(V), dict(cnt))
    k0 = [v for v in V if v.get('has_k0') and v.get('mode') == 'revision']
    print('reported revisions with some k_s = 0: %d, pass (i): %d' % (len(k0), sum(v['prop1_ii'] == 'pass' for v in k0)))
    cj = [v for v in k0 if v['verdict'].endswith(' causa_joint')]
    print('  of which CAUSA-joint: %d, pass: %d' % (len(cj), sum(v['prop1_ii'] == 'pass' for v in cj)))
    print('verdict diff:', len(diff))
    for d in diff:
        print('  ', d)


if __name__ == '__main__':
    main(sys.argv[1])
