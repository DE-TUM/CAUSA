"""Smoke test RQ3 (score).
1. eval/rq3_score/attribution/a12_attribution.py from the copied records: every row of attribution.csv and
   msl_single_source.csv must equal results/rq3_score/data/ as text (the '#' header excluded).
2. Re-propagation through the module (MATLAB p3_revise with k_s = 0, p3_measure): the three single removals
   of R-MED-2 (corpus) must equal the recorded removals in results/rq4_adjust/data/a5/subjects/
   v2_medical_R_MED_2_runs.jsonl bit for bit (printed with %.17g).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smoke_common import ROOT, compare_rows, matlab, out_dir, py, report, rows  # noqa: E402


def main():
    t0 = time.time()
    o = out_dir('rq3_score')
    py('eval/rq3_score/attribution/a12_attribution.py', o)
    rec = os.path.join(ROOT, 'results', 'rq3_score', 'data')
    d = []
    A, B = rows(os.path.join(o, 'attribution.csv')), rows(os.path.join(rec, 'attribution.csv'))
    d += compare_rows(A, B, ['task', 'source'], list(B[0].keys()), 'attribution.csv')
    M, N = rows(os.path.join(o, 'msl_single_source.csv')), rows(os.path.join(rec, 'msl_single_source.csv'))
    d += compare_rows(M, N, ['rule'], list(N[0].keys()), 'msl_single_source.csv')
    runs = os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'a5', 'subjects', 'v2_medical_R_MED_2_runs.jsonl')
    R = next(json.loads(l) for l in open(runs, encoding='utf-8') if l.startswith('{'))
    T = json.load(open(os.path.join(ROOT, 'eval', 'common', 'harness', 'tasks_original', 'v2_medical_R_MED_2.json')))
    t = T[0] if isinstance(T, list) else T
    srcs = [x['source'] for x in R['removal']]
    outf = os.path.join(o, 'med2_removals.txt')
    cmd = ("sc = load_mms_scenario(causa_subject('%s'), '%s'); f = fopen('%s','w'); S = {%s}; "
           "for j = 1:numel(S), fprintf(f, '%%s %%.17g\\n', S{j}, p3_measure(p3_revise(sc, S(j), 0), '%s', '%s')); end; fclose(f);"
           % (t['file'], t['sid'], outf, ', '.join("'%s'" % s for s in srcs), t['element'], t['kind']))
    matlab(cmd)
    got = dict(l.split() for l in open(outf) if l.strip())
    for x in R['removal']:
        if float(got[x['source']]) != x['value']:
            d.append('R-MED-2 removal %s: rerun %s, record %r' % (x['source'], got[x['source']], x['value']))
    return report('smoke_rq3', t0, d, '%d attribution rows, %d MSL rules, %d re-propagated removals' % (len(B), len(N), len(srcs)))


if __name__ == '__main__':
    sys.exit(0 if main()[0] else 1)
