"""Amendment A9, Stage 2: the rule's quantity at one k by the point replay (replay.py), for the refined
mode's iterate check on the Stage-1 gate subjects (user, 2026-10-08: bit-identical to the module).

usage: python a9_replay_cli.py <tape json> <k json {source: k}> <out json>
out: value, D, fallback_count.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import replay as RP  # noqa: E402
from a9_agreement import load_tape  # noqa: E402


def main(tapef, kf, outf):
    T = load_tape(tapef)
    k = {a: float(b) for a, b in json.load(open(kf, encoding='utf-8')).items()}
    r = RP.replay(T, k)
    json.dump(dict(value=r['value'], D=list(r['D']), fallback_count=r['fallback_count']), open(outf, 'w', encoding='utf-8'))


if __name__ == '__main__':
    main(*sys.argv[1:4])
