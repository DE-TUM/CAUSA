"""Amendment A9, Stage 3: exact mode (a9_exact.py) on every Stage-1 tape: CoCoME RT, the five MSL gate
subjects (Stage-3 subjects) and fixtures L03, L05 (Stage 4). Rule (i) only for SigGen C (user,
2026-10-08; the code path confirms it there; CoCoME's rule is limit_hi). Writes <out>/<n>_exact.json
and <out>/exact_summary.csv (each row: tape stamp, this code's commit), and incumbents.json for the
MATLAB re-propagation of every final incumbent (a9_verify.m).

usage: python a9_stage3_run.py <tape dir> <seeds json> <out dir>
"""
import csv
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RULE_I = {'R-MSL-SignalGenerator-C-eps10'}


def main(tdir, seedsf, out):
    os.makedirs(out, exist_ok=True)
    root = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
    code = subprocess.run(['git', '-C', root, 'rev-parse', '--short=12', 'HEAD'], capture_output=True, text=True).stdout.strip() or 'no-git'
    if subprocess.run(['git', '-C', root, 'status', '--porcelain'], capture_output=True, text=True).stdout.strip():
        code += ' DIRTY'
    rows, inc = [], []
    for tf in sorted(glob.glob(os.path.join(tdir, '*_tape.json')), key=lambda p: int(os.path.basename(p).split('_')[0])):
        n = os.path.basename(tf).split('_')[0]
        T = json.load(open(tf, encoding='utf-8'))
        of = os.path.join(out, '%s_exact.json' % n)
        subprocess.run([sys.executable, os.path.join(HERE, 'a9_exact.py'), tf, seedsf, '1' if T['task'] in RULE_I else '0', of], check=True)
        r = json.load(open(of, encoding='utf-8'))
        r.update(tape_stamp=T.get('stamp', ''), code=code)
        json.dump(r, open(of, 'w', encoding='utf-8'), indent=1)
        rows.append({k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in r.items()})
        if r.get('k'):
            inc.append(dict(n=int(n), task=r['task'], k=r['k'], replay_value=r['replay_value_at_incumbent'], eps=r['eps']))
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(os.path.join(out, 'exact_summary.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, keys, lineterminator='\n'); w.writeheader(); w.writerows(rows)
    json.dump(inc, open(os.path.join(out, 'incumbents.json'), 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main(*sys.argv[1:4])
