"""Wall time of Eq. 8 and of its exact certification, per violated rule and per library group (prepare_e2e.py lists).
  rules   approach/adjust/p3_plan.py in the records' remainder mode ('fixed'): the CAUSA-joint step of plan_task
          (solve_certified, then dual_upper_bound, or no_witness when no revision exists) on the committed info record;
          Eq. 8 = the time inside lp_max (the LP solves, HiGHS), certification = the rest of the step (exact rational
          checks of the candidates, the dual LPs and exact dual bound, the unrealizability witness)
  groups  results/library/v018/run_full.py, the group stage, in a temporary copy of the folder with timers inserted
          (no output of v018 is touched): Eq. 8 = the linprog calls, certification = the rest of the group step
          (per-rule k_min certificate, exact feasibility check, exact dual bound)
  One untimed warm-up; each time is the median of 3. Writes mms_python.jsonl and lib_python.jsonl.
usage: python time_e2e_python.py <dir>"""
import json
import os
import shutil
import statistics as st
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'approach', 'adjust'))
import p3_plan as PP  # noqa: E402

D = sys.argv[1]
PP.MODE = 'fixed'
ACC = {'lp': 0.0}
_lp = PP.lp_max


def lp_timed(*a, **k):
    t0 = time.perf_counter()
    try:
        return _lp(*a, **k)
    finally:
        ACC['lp'] += time.perf_counter() - t0


PP.lp_max = lp_timed


def joint_step(rec, t):
    a = PP.atom_of(rec, t)
    R_e = PP.as_list(rec['R_e'])
    if not R_e:
        return 'zero_source'
    srcs = a.sources()
    kk, val, nlp, stt, cand = PP.solve_certified(a, srcs, {s: 0.0 for s in srcs}, srcs, retry=True)
    if stt not in ('ok', 'no_certificate'):
        return PP.no_witness(a, R_e)
    if kk is None:
        return 'no_certificate'
    PP.dual_upper_bound(a, srcs, {s: 0.0 for s in srcs}, srcs)
    return 'ok'


def rules():
    out = []
    for t in json.load(open(os.path.join(D, 'mms_tasks.json'), encoding='utf-8')):
        rec = [json.loads(l) for l in open(os.path.join(ROOT, t['info_file']), encoding='utf-8')
               if l.startswith('{') and json.loads(l)['task'] == t['id']][0]
        if rec.get('D_status') != 'ok':
            out.append(dict(subject=t['subject'], id=t['id'], status='element_undefined')); continue
        joint_step(rec, t)                                             # warm-up
        tl, tc = [], []
        for _ in range(3):
            ACC['lp'] = 0.0
            t0 = time.perf_counter(); status = joint_step(rec, t); tot = time.perf_counter() - t0
            tl.append(ACC['lp']); tc.append(tot - ACC['lp'])
        out.append(dict(subject=t['subject'], id=t['id'], status=status, eq8_s=st.median(tl), certification_s=st.median(tc)))
    return out


PATCH = [
    ("        unreal = []\n", "        _T0 = time.perf_counter(); _TLP = 0.0\n        unreal = []\n"),
    ("                res = linprog(", "                _t1 = time.perf_counter(); res = linprog("),
    ("                              method='highs')\n                if res.status != 0:",
     "                              method='highs'); _TLP += time.perf_counter() - _t1\n                if res.status != 0:"),
    ("        groups.append(dict(gid=gid,",
     "        _TIMES.append(dict(group=gid, verdict=verdict, total_s=time.perf_counter() - _T0, eq8_s=_TLP))\n        groups.append(dict(gid=gid,"),
    ("import csv\n", "import csv\nimport time\n_TIMES = []\n"),
]


def groups():
    tmp = tempfile.mkdtemp(prefix='e2e_lib_')
    try:
        V = os.path.join(tmp, 'v018')
        shutil.copytree(os.path.join(ROOT, 'results', 'library', 'v018'), V,
                        ignore=shutil.ignore_patterns('__pycache__', 'audit_el', 'audit_in'))
        for dp, dn, fn in os.walk(V):
            for x in fn:
                os.chmod(os.path.join(dp, x), 0o644)
        p = os.path.join(V, 'run_full.py')
        s = open(p, encoding='utf-8').read()
        for a, b in PATCH:
            assert s.count(a) == 1, a
            s = s.replace(a, b)
        s += "\njson.dump(_TIMES, open(os.path.join(OUT, '_times.json'), 'w'))\n"
        open(p, 'w', encoding='utf-8').write(s)
        runs = []
        for i in range(4):                                             # warm-up + 3
            subprocess.run([sys.executable, '-B', p], check=True, cwd=V, capture_output=True)
            if i:
                runs.append(json.load(open(os.path.join(V, '_times.json'))))
        out = []
        for j, g in enumerate(runs[0]):
            lp = [r[j]['eq8_s'] for r in runs]; tot = [r[j]['total_s'] for r in runs]
            out.append(dict(group=g['group'], verdict=g['verdict'], eq8_s=st.median(lp),
                            certification_s=st.median([b - a for a, b in zip(lp, tot)])))
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    for name, rows in (('mms_python.jsonl', rules()), ('lib_python.jsonl', groups())):
        with open(os.path.join(D, name), 'w', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r) + '\n')
        print(name, len(rows))
