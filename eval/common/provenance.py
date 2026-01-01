"""Provenance stamps for the audit's Python stages (audit-v21).

The stamp is the form-H line tools/make_numbers.py checks (docs/PROVENANCE.md, Provenance stamps):
    # provenance analysis=<sha12> core=n/a declared=n/a python=<ver> at=<iso> generator=<path> from=<inputs>
analysis = the commit the stage runs at. A stage refuses to stamp from a working tree with uncommitted or
untracked changes (the same rule as mmscore.runProvenance's DIRTY flag): its inputs must be committed.
Readers skip leading '#' lines (rows()).
"""
import csv, datetime, io, os, platform, subprocess, sys

AUDIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(AUDIT)


def _git(*args):
    return subprocess.run(['git', '-C', ROOT, *args], capture_output=True, text=True, check=True).stdout.strip()


def stamp_line(generator, sources):
    """The stage's stamp; exits 2 if the tree is not clean."""
    st = _git('status', '--porcelain')
    if st:
        print('REFUSED: the working tree is not clean, so the stamp would not name the inputs:\n' + st,
              file=sys.stderr)
        sys.exit(2)
    sha = _git('rev-parse', '--short=12', 'HEAD')
    at = datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S')
    gen = os.path.relpath(os.path.abspath(generator), ROOT).replace('\\', '/')
    return (f'# provenance analysis={sha} core=n/a declared=n/a python={platform.python_version()} at={at} '
            f'generator={gen} from={";".join(sources)}')


def rows(path):
    """csv.DictReader rows of a CSV whose leading '#' lines (stamps) are skipped."""
    with open(path, newline='', encoding='utf-8') as f:
        lines = [l for l in f if not l.startswith('#')]
    return list(csv.DictReader(io.StringIO(''.join(lines))))
