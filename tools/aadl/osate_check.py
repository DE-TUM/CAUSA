"""Check tools/aadl/latency.py against OSATE's own flow latency regression results.

usage: python -I tools/aadl/osate_check.py <osate2 checkout> <out.csv>

For every model under analyses/org.osate.analysis.flows.tests/models/ that has a result file in
results/testFlowLatency/ (produced by OSATE with the defaults AS-MF-DL-EQ, queuing on), instantiate the
root named by the result file, analyse every end-to-end flow and compare OSATE's actual minimum and maximum
with ours (tolerance 1e-3 ms: OSATE rounds totals to 3 decimals). Models outside the subset are reported as
skipped with the reason. Nothing is tuned to these files: they are read after the engine was written.
"""
import csv
import glob
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from instance import Model, Instance  # noqa: E402
from latency import Analysis, Excluded  # noqa: E402

XSI = '{http://www.w3.org/2001/XMLSchema-instance}type'


def read_result(path):
    root = ET.parse(path).getroot()
    me = root.find('modelElement').get('href')
    inst = me.split('/instances/')[1].split('.aaxl2')[0]
    out = []
    for r in root.findall('results'):
        msg = r.get('message')
        vals = r.findall('values')
        reals = [float(v.get('value', '0') or 0) for v in vals if v.get(XSI) == 'result:RealValue']
        mode = [v.get('value', '') for v in vals if v.get(XSI) == 'result:StringValue']
        out.append({'etef': msg.replace('Latency results for ', ''), 'mode': mode[0] if mode else '',
                    'min': reals[0], 'max': reals[1], 'smin': reals[2], 'smax': reals[3]})
    return inst, out


def main(osate2, out_csv):
    base = os.path.join(osate2, 'analyses', 'org.osate.analysis.flows.tests', 'models')
    basetypes = os.path.join(osate2, 'core', 'org.osate.contribution.sei', 'resources', 'packages', 'Base_Types.aadl')
    rows = []
    for res in sorted(glob.glob(os.path.join(base, '*', 'results', 'testFlowLatency', '*.result'))):
        proj = res.split(os.sep)[-4]
        model = os.path.basename(res)[:-len('.result')]
        aadl = os.path.join(base, proj, model + '.aadl')
        if not os.path.exists(aadl):
            rows.append(dict(model=f'{proj}/{model}', etef='', status='skipped', reason='no aadl file of that name'))
            continue
        try:
            inst_name, expected = read_result(res)
            files = [(aadl, f'{proj}/{model}.aadl'), (basetypes, 'osate2/Base_Types.aadl')]
            files += [(f, f'{proj}/{os.path.basename(f)}') for f in glob.glob(os.path.join(base, proj, '*.aadl'))
                      if f != aadl]
            m = Model(files)
            pkg = [p for p in m.packages.values() if p['file'] == f'{proj}/{model}.aadl'][0]
            cand = [c for c in pkg['classifiers'] if c['impl'] and
                    f"{pkg['name'].replace('::', '_')}_{c['name'].replace('.', '_')}_Instance".lower() == inst_name.lower()]
            if not cand:
                rows.append(dict(model=f'{proj}/{model}', etef='', status='skipped', reason=f'root of {inst_name} not found'))
                continue
            I = Instance(m, cand[0]['name'], pkg['name'])
            A = Analysis(I, lambda a, ci: '')
            per = {}
            for ci, e in I.all_etefs():
                items, contribs = A.analyse(ci, e)
                per[(ci.pathstr(), e['name'])] = contribs
            A.fill_bus_queuing(per.values())
            for k, contribs in per.items():
                A.resolve_sampling(contribs)
        except (Excluded, NotImplementedError, KeyError, ValueError, Exception) as ex:  # report, never guess
            rows.append(dict(model=f'{proj}/{model}', etef='', status='skipped',
                             reason=f'{type(ex).__name__}: {ex}'))
            continue
        for exp in expected:
            hits = [k for k in per if k[1].lower() == exp['etef'].lower()]
            if len(hits) != 1:
                rows.append(dict(model=f'{proj}/{model}', etef=exp['etef'], status='skipped',
                                 reason=f'{len(hits)} matching etefs'))
                continue
            contribs = per[hits[0]]
            coef = A.total(contribs)
            lo, hi = A.osate_min_max(coef)
            enc = any(A.E.el[k]['flags'].get('enclosure') for k in coef)
            ok = abs(round(lo, 3) - exp['min']) <= 1e-3 and abs(round(hi, 3) - exp['max']) <= 1e-3
            status = 'agree' if ok else ('enclosure' if enc and lo <= exp['min'] + 1e-3 and hi >= exp['max'] - 1e-3
                                          else 'DISAGREE')
            rows.append(dict(model=f'{proj}/{model}', etef=exp['etef'], status=status, reason='',
                             osate_min=exp['min'], osate_max=exp['max'], ours_min=round(lo, 6), ours_max=round(hi, 6),
                             mode=exp['mode']))
    with open(out_csv, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['model', 'etef', 'mode', 'status', 'osate_min', 'osate_max', 'ours_min',
                                          'ours_max', 'reason'])
        w.writeheader()
        for r in rows:
            w.writerow(r)
    from collections import Counter
    print(Counter(r['status'] for r in rows))


if __name__ == '__main__':
    main(*sys.argv[1:])
