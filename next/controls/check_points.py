"""Check the directed traces, or run both native probes in a fresh local folder."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from small import read, digest, sha

MODES = ('main', 'mini-lazy')


def gap(case, path):
    """Distance from a withheld point to the closest point on the trace."""
    a = case['start']
    target = case['target']
    d = math.dist(a, target)
    assert path and math.dist(a, path[0]) < .0001
    for b in path:
        assert len(b) == 3 and all(map(math.isfinite, b))
        u = [y-x for x, y in zip(a, b)]
        v = [y-x for x, y in zip(a, target)]
        t = sum(x*y for x, y in zip(u, v)) / max(1.e-15, sum(x*x for x in u))
        closest = [x + min(1., max(0., t)) * y for x, y in zip(a, u)]
        d = min(d, math.dist(closest, target))
        a = b
    return d


def report():
    data = read(HERE / 'observations.json')
    assert data['probe'] == sha(HERE / 'probe.cpp')
    assert set(data['scans']) == {'PHerc1451', 'PHercParis4'}
    counts = Counter()
    for scan, d in data['scans'].items():
        assert {pair['file'] for pair in d['targets']} == set(d['files'])
        assert all({r['direction'] for r in c['case']} == {1, -1} for c in d['targets'])
        cases = [c for pair in d['targets'] for c in pair['case']]
        assert len(cases) == (24 if scan == 'PHerc1451' else 8)
        methods = d['methods']
        for mode in MODES:
            m = methods[mode]
            assert m['config'] == dict(cap=32, lazy=mode != 'main', normal_channels=[4, 5],
                                       preserve=True, sampling_window=64 if mode == 'main' else 24)
            assert set(m['opened']) == {'U', 'E'}
            for items in m['opened'].values():
                assert items and len(items) == len(set(items)) and set(items) <= set(d['inputs'])
            for rec in m['traces']:
                assert rec['upstream'] == rec['new'] and len(rec['new']) == 64
        counts['files'] += len(d['files'])
        counts['objects'] += len(d['inputs'])
        counts['bytes'] += sum(f['bytes'] for f in d['inputs'].values())
        for i, c in enumerate(cases):
            assert 160 <= c['arc'] <= 512 and math.dist(c['target'], c['start']) >= .75*c['arc']
            assert abs(math.hypot(*c['axis'])-1) < 1.e-6
            a, b = [methods[q]['traces'][i]['points'] for q in MODES]
            x, y = gap(c, a), gap(c, b)
            counts['starts'] += 1
            counts['changed_between_settings'] += a != b
            for radius in [8, 16, 32]:
                counts[f'full_{radius}'] += x <= radius
                counts[f'capped_{radius}'] += y <= radius
                counts['changes_at_' + str(radius)] += (x <= radius) != (y <= radius)
            counts[scan + '_16'] += x <= 16
    return dict(counts)


def fresh(args):
    data = read(HERE / 'observations.json')
    args.out.mkdir()
    for scan, d in data['scans'].items():
        folder = args.out / scan
        folder.mkdir()
        cache = args.cache / scan
        for k, h in d['inputs'].items():
            f = cache / k
            assert f.is_file() and f.stat().st_size == h['bytes'] and sha(f) == h['sha256'], k
        (folder / 'original').symlink_to((cache / 'original').resolve(), target_is_directory=True)
        starts = [{k: row[k] for k in ('start', 'axis', 'limit')}
                  for t in d['targets'] for row in t['case']]
        (folder / 'starts.json').write_text(json.dumps(starts, allow_nan=False), encoding='utf-8')
        for mode in MODES:
            ref = d['methods'][mode]
            actual = {}
            for name, exe in [('U', args.reference), ('E', args.new)]:
                dest = folder / (mode + '-' + name)
                subprocess.run([exe, 'volume', 'seeds', '0', '0', '0', dest, mode, '0', '0', '0', '0'],
                               cwd=folder, check=True)
                opened = (dest / 'input-keys.tsv').read_text().splitlines()
                assert opened and all(v == '1' and k in d['inputs'] for k, v in
                                      (item.split('\t') for item in opened))
                sample = read(dest / 'paths.json')
                actual[name] = [row['result'] for row in sample.pop('runs')]
                assert sample == ref['config']
            assert actual['E'] == actual['U']
            for r, expected in zip(actual['E'], ref['traces'], strict=True):
                assert digest(r) == expected['new'] and r['points'] == expected['points']
            print(scan, mode, 'matched', len(actual['E']), 'traces, including step records')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('cache', 'reference', 'new', 'out'):
        p.add_argument('--' + key, type=lambda a: Path(a).resolve())
    args = p.parse_args()
    print(report())
    if any(vars(args).values()):
        if not all(vars(args).values()):
            p.error('use all four options for a fresh run')
        fresh(args)
