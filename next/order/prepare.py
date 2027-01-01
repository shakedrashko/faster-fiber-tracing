"""Prepare one locally verified six-scroll test case outside this repository.

Without --fetch or --cache this is a dry run. Use a fresh --out folder when
staging files. The cache for a scan contains original/ and ct.zarr/.
With --villa and --build, run one trusted local build and verify the result
against the recorded upstream output. Use --ordered for the four-worker build.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from example import download, load, require

S3 = 'https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/'
INDEX = ROOT / 'reproduction/sources/inputs-scan1.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plan(record, site):
    require(digest(INDEX) == record['inputs'], 'unexpected original data manifest')
    scan = load(INDEX)['scrolls'][site]
    extension, = [p for p in HERE.glob('*.json') if digest(p) == record['extended']]
    extra = load(extension)[site]
    require(not set(extra).intersection(scan['files']), 'unexpected overlap')
    files = {**scan['files'], **extra}
    jobs = {}
    # Keep all recorded support for this scan. The low and middle sites share metadata.
    for key, meta in sorted(files.items()):
        require(re.fullmatch(r'(?:original|ct\.zarr)/(?:[a-z0-9]+/)*(?:\d+|\.z(?:attrs|array|group))', key),
                'unexpected object name')
        parent, tail = key.split('/', 1)
        src = scan['sources'][parent]
        require(src.startswith(site + '/') and src.endswith('.zarr/') and '..' not in src and
                re.fullmatch(r'[A-Za-z0-9_./-]+', src), 'unexpected scan source')
        require(meta['status'] == 200 and 0 < meta['bytes'] <= 2**21 and
                re.fullmatch('[0-9a-f]{64}', meta['sha256']), 'invalid size, digest or status')
        jobs[key] = (S3 + src + tail, meta['bytes'], meta['sha256'])
    group = [r for r in record['rows'] if r['site'] == site]
    require(len(group) == 3 and all(set(r['opened']) <= set(jobs) for r in group),
            'choose a complete three-build comparison')
    row, = [r for r in group if r['build'] == 'U1']
    require(all(r['pages'] == row['pages'] for r in group), 'different saved pages')
    cfg = json.loads(json.dumps(row['effective']))
    require(cfg.pop('reverse_policy_version') == 1 and cfg['trace'].pop('base_voxel_size_um') is None,
            'unexpected defaults')
    require(cfg['stream']['workers'] == 1 and 'ordered_workers' not in cfg['stream'], 'unexpected baseline')
    require(cfg['source_identity'] == 'fixture:' + files['original/.zattrs']['sha256'], 'wrong data identity')
    return jobs, cfg


def compact(record, site, jobs):
    # Include all keys read by any of the three builds and all Zarr metadata.
    # Check CT coverage as the section viewer also reads the local 2x2x2 cube.
    from itertools import product
    require(record['mode'] == 'limited', 'use the capped six-site record for compact mode')
    rows = [r for r in record['rows'] if r['site'] == site]
    require({r['build'] for r in rows} == {'U1', 'E1', 'O4'}, 'missing trace log')
    keys = {k for r in rows for k in r['opened']}
    keys.update(k for k in jobs if k.split('/')[-1].startswith('.'))
    center = load(INDEX)['scrolls'][site]['sites']['low']['center_xyz'][::-1]
    axes = (range(x // 512 - 1, x // 512 + 1) for x in center)
    cube = {'ct.zarr/2/' + '/'.join(map(str, p)) for p in product(*axes)}
    require(cube <= keys <= set(jobs), 'incomplete compact plan')
    return {k: jobs[k] for k in sorted(keys)}


def stage(jobs, cfg, out, cache):
    require(not out.is_relative_to(ROOT) and not out.exists(), 'use a fresh path outside the repository')
    require(cache is None or cache.is_dir(), 'missing local data cache')
    out.mkdir(parents=True)
    data = out / 'input'
    for parent in sorted({(data / key).parent for key in jobs}):
        parent.mkdir(parents=True, exist_ok=True)

    def copy(item):
        key, (url, size, sha) = item
        if cache is None:
            raw = download(url, size)
        else:
            src = cache / key
            require(src.is_file() and src.stat().st_size == size and src.resolve().is_relative_to(cache),
                    'missing or inconsistent source ' + key)
            raw = src.read_bytes()
        require(len(raw) == size and hashlib.sha256(raw).hexdigest() == sha, 'bad data ' + key)
        dest = data / key
        require(dest.resolve() == dest, 'unexpected output path')
        with dest.open('xb') as f:
            f.write(raw)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(copy, jobs.items()))
    cfg['prediction_manifest'] = str(data / 'original/.zattrs')
    cfg['stream']['ct_locator'] = str(data / 'ct.zarr')
    with (out / 'trace.json').open('x', encoding='utf-8') as f:
        json.dump(cfg, f, indent=2, allow_nan=False)
        f.write('\n')
    print('Inputs verified. Use', out / 'trace.json')


def trace(args, out, record, build_info):
    import os
    import subprocess
    import time
    from compare_builds import bounded, libraries, observe
    from order.compare import matching, policy_counts

    launcher, modules, sources = build_info
    cfg = load(out / 'trace.json')
    if args.ordered:
        cfg['stream'].update(workers=4, ordered_workers=True)
    baseline, = [r for r in record['rows'] if r['site'] == args.site and r['build'] == 'U1']
    names = bounded(cfg)
    require(set(baseline['pages']) == names, 'unexpected tile keys')
    require(libraries(args.build) == modules and digest(launcher) == record['script'], 'build changed')
    job = out / 'run'
    job.mkdir()
    path = job / 'config.json'
    path.write_text(json.dumps(cfg, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    env = dict(os.environ, VC_BUILD_DIR=str(args.build), PYTHONDONTWRITEBYTECODE='1')
    with (job / 'log.txt').open('xb') as log:
        start = time.monotonic()
        subprocess.run([sys.executable, '-B', launcher, path, job / 'out'],
                       env=env, cwd=job, stdout=log, check=True)
        seconds = time.monotonic() - start
    result = observe(job, names, cfg, seconds)
    require(result['workers'] == cfg['stream']['workers'], 'different number of workers')
    result['counts'] = policy_counts(load(job / 'out/summary.json'))
    target = dict(pages=baseline['pages'], counts=policy_counts(baseline['summary']))
    comparison, = matching([target, result])
    report = dict(site=args.site, mode=record['mode'], record=digest(args.record),
                  launcher=record['script'], modules=modules, sources=sources, ordered=args.ordered,
                  observed=result, comparison=comparison)
    with (out / 'report.json').open('x', encoding='utf-8') as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write('\n')
    print('Compared with upstream at', args.site, 'using', result['workers'], 'tracing workers')
    if comparison['different_pages'] or comparison['different_counts']:
        print('Differences:', comparison)
        raise SystemExit(2)
    print('Matched', len(names), 'compressed tiles and all nontiming counters,',
          result['seed_candidates'], 'seeds,', result['pieces'], 'pieces.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', type=Path, required=True)
    parser.add_argument('--site', choices=sorted(load(INDEX)['scrolls']), required=True)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--fetch', action='store_true')
    source.add_argument('--cache', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--villa', type=Path)
    parser.add_argument('--build', type=Path)
    parser.add_argument('--ordered', action='store_true')
    parser.add_argument('--compact', action='store_true',
                        help='only the objects used by the three capped runs plus metadata')
    args = parser.parse_args()
    if bool(args.villa) != bool(args.build) or (args.ordered and not args.build):
        parser.error('supply --villa and --build together for a local trial')
    if (args.out or args.build) and not (args.cache or args.fetch):
        parser.error('choose --cache or --fetch to prepare local inputs')
    require(args.record.resolve().parent == HERE and args.record.suffix == '.json', 'choose a published record')
    inventory = load(HERE.parent / 'inventory.json')
    require(digest(args.record) == inventory['order/' + args.record.name], 'record changed')
    record = load(args.record)
    jobs, cfg = plan(record, args.site)
    if args.compact:
        jobs = compact(record, args.site, jobs)
    print(args.site, record['mode'], len(jobs), 'objects,', sum(v[1] for v in jobs.values()), 'bytes')
    print('Data terms https://scrollprize.org/data#licenses')
    if args.fetch or args.cache:
        if args.out is None:
            parser.error('supply --out when staging')
        out = args.out.expanduser().resolve()
        if args.build:
            sys.path.insert(0, str(HERE.parent))
            from single import inspect
            args.villa = args.villa.expanduser().resolve()
            args.build = args.build.expanduser().resolve()
            build_info = inspect(args)
        stage(jobs, cfg, out, args.cache.expanduser().resolve() if args.cache else None)
        if args.build:
            trace(args, out, record, build_info)


if __name__ == '__main__':
    main()
