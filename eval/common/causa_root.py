"""CAUSA replication package: the package root and the path maps (Python side; causa_root.m and
causa_subject.m are the MATLAB side).

root()                    the CAUSA root (the folder holding the file CAUSA_ROOT)
subject(path)             a scenario or fixture path as written in a task file or record of the source
                          repository (relative `data/...`, `eval_fix/.../fixtures/...`, or an absolute
                          path into the MSL rule checkout) -> the path under subjects/
record_path(ref, path)    a record path at a source ref (as the generators used it with `git show`)
                          -> the copied file under results/ (eval/common/record_map.json)
record(ref, path)         its text
record_list(ref, prefix)  the copied files under a record prefix, as source-relative paths
ref_commit(ref)           the commit of a source ref, as recorded at import
"""
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))

SUBJECTS = [  # (source prefix, CAUSA prefix); first match wins, '\\' normalised to '/'
    ('data/CPS-MMS-dataset/', 'subjects/corpus/data/CPS-MMS-dataset/'),
    ('data/DeltaIOT-data/', 'subjects/corpus/data/DeltaIOT-data/'),
    ('data/CoCoME-data/', 'subjects/cocome/'),
    ('data/external/uncertaintree/', 'subjects/uncertaintree/'),
    ('data/fixtures/', 'subjects/fixtures/data/'),
    ('msl/scenarios_json_v021/', 'subjects/msl/scenarios/'),
    ('eval_fix/phase3_build/fixtures/', 'subjects/fixtures/rq34/'),
    ('eval_fix/phase2/fixtures_hinge/', 'subjects/fixtures/rq2_hinge/'),
    ('eval_fix/phase2/fixtures/', 'subjects/fixtures/rq2/'),
    ('eval_fix/a6/fixtures/', 'subjects/fixtures/nonlinear/a6/'),
    ('eval_fix/a8/fixtures/', 'subjects/fixtures/nonlinear/a8/'),
    ('eval_fix/a9/fixtures/', 'subjects/fixtures/nonlinear/a9/'),
    ('results/a9/stage1/', 'results/rq4_adjust/data/global_search/tapes_stage1/'),
    ('subjects/', 'subjects/'),  # a path already relative to the package root (MSL task files)
]


def root():
    d = _HERE
    while not os.path.isfile(os.path.join(d, 'CAUSA_ROOT')):
        p = os.path.dirname(d)
        if p == d:
            raise RuntimeError('CAUSA_ROOT marker not found above %s' % _HERE)
        d = p
    return d


def subject(path):
    p = path.replace('\\', '/')
    for a, b in SUBJECTS:
        i = p.find(a)
        if i == 0 or (i > 0 and p[i - 1] == '/'):
            return os.path.join(root(), *(b + p[i + len(a):]).split('/'))
    if os.path.isabs(path):
        return path
    raise KeyError('no subjects/ mapping for %s' % path)


def _map():
    return json.load(open(os.path.join(root(), 'eval', 'common', 'record_map.json'), encoding='utf-8'))


def record_path(ref, path):
    for r, a, b in _map()['records']:
        if r == ref and path.startswith(a):
            return os.path.join(root(), *(b + path[len(a):]).split('/'))
    raise KeyError('no record mapping for %s:%s' % (ref, path))


def record(ref, path):
    return open(record_path(ref, path), encoding='utf-8').read()


def record_list(ref, prefix):
    base = record_path(ref, prefix)
    out = []
    for dp, _, fs in os.walk(base):
        for f in fs:
            out.append(prefix.rstrip('/') + '/' + os.path.relpath(os.path.join(dp, f), base).replace('\\', '/'))
    return sorted(out)


def ref_commit(ref):
    return _map()['refs'][ref]
