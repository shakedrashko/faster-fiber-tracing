"""Compare four completed local runs from reproduction/region/compare_builds.py.

Usage: python -B next/paths.py RUNS --out PATHS.json
Compare the same nonempty 3D region in both orders. Uses base voxels. Requires
NumPy, SciPy, numcodecs and msgpack. Only use with trusted local trace data.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'reproduction' / 'region'))
import compare_builds as cli
from region import BOX
import crossings as cx
import geometry as geo

PAIRS = {
    'reference_repeat': [(0, 3)],
    'candidate_repeat': [(1, 2)],
    'between': [(0, 1), (0, 2), (3, 1), (3, 2)]
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def extract(row, tiles):
    pages = row['pages']
    cli.check(set(pages) == {f.name for f in tiles.glob('*.msgpack.zst')}, 'page inventory')
    points = []
    for key in sorted(pages):
        points.extend(geo.geometry.page_data(tiles / key, row))
    cli.check(len(points) == row['pieces'] > 0, 'record count')
    if 'points' in row:
        cli.check(sum(map(len, points)) == row['points'], 'point count')
    seg = geo.geometry.segments(points)
    length = float(seg[-1].sum())
    cli.check(math.isclose(length, row.get('length', row.get('kept_base')), rel_tol=1e-8), 'path length')
    return seg, cx.crossings(points)


def measure(rows, folders, box, spacing):
    """Rows and folders must be in reference, candidate, candidate, reference order."""
    cli.check(__debug__, 'run without -O')
    cli.check(len(rows) == len(folders) == 4, 'need four runs')
    cli.check(all(set(row['pages']) == set(rows[0]['pages']) for row in rows), 'different tile sets')
    geo.geometry.tests()
    cx.tests()
    limits = geo.np.asarray(box, dtype=float)
    cli.check(limits.shape == (2, 3) and geo.np.isfinite(limits).all()
              and (limits[0] < limits[1]).all(), 'invalid box')
    old_box, old_mid = cx.BOX, cx.MID
    try:
        cx.BOX, cx.MID = limits, limits.mean(axis=0)
        items = [extract(r, path) for r, path in zip(rows, folders)]
    finally:
        cx.BOX, cx.MID = old_box, old_mid
    result = dict(box=box, radii=[1, 4, 8], abs_cosine=.8, crossing_radii=[4, 8, 16],
                  pages=[digest(r['pages']) for r in rows], lengths=[float(q[0][2].sum()) for q in items],
                  crossing_counts=[list(map(len, q[1])) for q in items], groups={})
    for group, pairs in PAIRS.items():
        paths = {}
        matches = {}
        for i, j in pairs:
            key = f'{i}-{j}'
            seg, a = items[i]
            other, b = items[j]
            matches[key] = [cx.match(u, v) for u, v in zip(a, b)]
            for h in spacing:
                paths.setdefault(str(h), {})[key] = geo.compare(seg, other, h)
        result['groups'][group] = dict(paths=paths, crossings=matches)
        fractions = geo.combined(list(paths['1.0'].values()))['symmetric']
        crossings = cx.pool(row for v in matches.values() for row in v)
        print(group, 'unmatched length at 1/4/8 voxels', *(f'{n:.3%}' for n in fractions),
              'unmatched center crossings at 4/8/16 voxels',
              *('n/a' if v is None else f'{v:.3%}' for v in crossings['unmatched']), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--half', action='store_true', help='also sample at half-voxel spacing')
    args = parser.parse_args()
    cli.check(not args.out.exists(), 'choose a new output file')
    report = cli.read(args.runs / 'report.json')
    rows = report['runs']
    cli.check(cli.summarize(rows) == report['comparison'], 'comparison changed')
    config = args.runs / 'config.json'
    cli.check(cli.digest(config) == report['configuration'], 'config changed')
    box = cli.read(config)['stream']['box_base_xyz']
    folders = [args.runs / str(i) / 'out' / 'tiles' for i in range(4)]
    result = measure(rows, folders, box, [1., .5] if args.half else [1.])
    with args.out.open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=1, allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    main()
