"""AADL gate G3: the pre-registered RQ1 mutation generator (eval/rq1_audit/mutants/mutate_v2.py, unchanged, imported)
applied to the AADL audit inputs subjects/aadl/*/audit/*.json (mag arr rules; valhi rules are not in the audit inputs).

The generator's build() is called per input with the baseline audit of the clean input (OUTDIR/base.csv, g3_audit.m
'base'). Reading arr only. M6 needs the retained-reading baseline, which the AADL inputs do not have: build() looks the
rule up in the ret baseline, finds no defined row and emits no M6 mutant. An input that violates a precondition of the
pre-registered expectations (the generator stops with SystemExit) is skipped and listed.
Writes OUTDIR/mut/<op>/<input>__<site>.json and OUTDIR/index.csv.
usage: python -I mutate_aadl.py <worktree> <outdir>"""
import collections
import csv
import importlib.util
import json
import os
import sys

WT, OUT = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location('mutate_v2', os.path.join(WT, 'eval', 'rq1_audit', 'mutants', 'mutate_v2.py'))
mv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mv)


def rows(p):
    with open(p, encoding='utf-8') as f:
        return list(csv.DictReader(l for l in f if not l.startswith('#')))


BASE = {(r['scenario'], r['rule_id']): r for r in rows(os.path.join(OUT, 'base.csv'))}
NOT_RUN = collections.defaultdict(lambda: {'status': 'not_run'})
mv.load_baseline = lambda reading: BASE if reading == 'arr' else NOT_RUN

index, skipped = [], []
inputs = []
for s in sorted(os.listdir(os.path.join(WT, 'subjects', 'aadl'))):
    d = os.path.join(WT, 'subjects', 'aadl', s, 'audit')
    if os.path.isdir(d):
        inputs += [(s, os.path.join(d, fn)) for fn in sorted(os.listdir(d)) if fn.endswith('.json')]
for subj, path in inputs:
    dom = os.path.basename(path)[:-5]
    arch = mv.Arch({k: v for k, v in json.load(open(path, encoding='utf-8')).items() if k != 'provenance'})
    try:
        muts = mv.build('arr', dom, arch, BASE, arch.steps_full())
    except SystemExit as e:
        skipped.append((dom, str(e)))
        continue
    for mut in muts:
        md = mut['mutation']
        md['subject'] = subj
        md['variant'] = 'B' if dom.endswith('_b') else 'A'
        d = os.path.join(OUT, 'mut', md['op'])
        os.makedirs(d, exist_ok=True)
        site = mut['id'].split('__', 1)[1].replace('/', '_')
        p = os.path.join(d, '%s__%s.json' % (dom, site))
        with open(p, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(mut, f, indent=1)
        index.append([os.path.relpath(p, OUT).replace('\\', '/'), 'arr', md['op'], md['class'], dom, subj, md['variant'],
                      md['site_element'], md['base'], md['target_rule'] or '', int(md['control'])])
with open(os.path.join(OUT, 'index.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['file', 'reading', 'op', 'class', 'domain', 'subject', 'variant', 'site_element', 'base', 'target_rule', 'control'])
    w.writerows(index)
with open(os.path.join(OUT, 'skipped_inputs.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['input', 'reason'])
    w.writerows(skipped)
print('inputs %d, mutants %d, skipped inputs %d' % (len(inputs), len(index), len(skipped)))
print(collections.Counter((r[2], 'control' if r[10] else 'defect', r[6]) for r in index))
for s in skipped:
    print('  skipped', s)
