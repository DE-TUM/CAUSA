"""Provenance for Python-written outputs (rule-audit docs/PROVENANCE.md, Provenance stamps,
form H). A Python output is stamped with the code commit it was produced from
(analysis=, from git at run time; DIRTY if the code tree differs) and the core fields of
the MATLAB output it reads (core=, declared=, pin_ok= copied from that input's own stamp;
n/a when the input carries none). Readers skip every line starting with '#'.

    from prov import out_dir, nocomment, stamp_line
    OUT = out_dir(__file__)                      # P2_OUT overrides <script dir>/out
    for line in nocomment(open(path)): ...
    f.write(stamp_line([input_path], 'eval_fix/phase2/certify.py'))
"""
import datetime
import os
import platform
import re
import subprocess

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
_STAMP = re.compile(r'^#\s*provenance\s+analysis=(\S+).*?\bcore=(\S*)(?:.*?\bdeclared=(\S*))?(?:.*?\bpin_ok=([01]))?')


def out_dir(script):
    """Outputs live outside the code checkout's tracked tree: $P2_OUT if set, else <script dir>/out."""
    return os.environ.get('P2_OUT') or os.path.join(os.path.dirname(os.path.abspath(script)), 'out')


def nocomment(lines):
    for line in lines:
        if not line.startswith('#'):
            yield line


def read_stamp(path):
    with open(path, encoding='utf-8') as f:
        for _ in range(5):
            line = f.readline()
            if not line or not line.startswith('#'):
                break
            m = _STAMP.match(line.strip())
            if m:
                return dict(analysis=m.group(1), core=m.group(2) or 'n/a', declared=m.group(3) or 'n/a',
                            pin_ok=m.group(4))
    return None


def _git(*a):
    return subprocess.run(['git', '-C', ROOT, *a], capture_output=True, text=True).stdout.strip()


def stamp_line(inputs, generator):
    sha = _git('rev-parse', '--short=12', 'HEAD') or 'no-git'   # a plain copy without .git (the unpacked zip)
    dirty = ' (DIRTY WORKING TREE)' if _git('status', '--porcelain') else ''
    st = None
    for p in inputs:
        st = read_stamp(p) if os.path.exists(p) else None
        if st:
            break
    core = st['core'] if st else 'n/a'
    decl = st['declared'] if st else 'n/a'
    pin = (' pin_ok=%s' % st['pin_ok']) if (st and st['pin_ok'] is not None) else ''
    return '# provenance analysis=%s%s core=%s declared=%s%s python=%s at=%s generator=%s from=%s\n' % (
        sha, dirty, core, decl, pin, platform.python_version(),
        datetime.datetime.now().isoformat(timespec='seconds'), generator,
        ';'.join(os.path.basename(p) for p in inputs))
