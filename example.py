"""Prepare a small, real PHercParis4 example for the two-build comparison.

Run without arguments to inspect the download. Use --fetch or a local copy of
the inputs. No packages beyond the Python standard library are needed here.
The trace itself requires the two Volume Cartographer builds in README.md.
SPDX-License-Identifier: MIT
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / 'reproduction'
SOURCE = 'https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHercParis4/'


def load(p):
    return json.loads(p.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url, maximum):
    for attempt in range(4):
        try:
            with urllib.request.build_opener(NoRedirect()).open(url, timeout=60) as stream:
                require(stream.status == 200 and stream.geturl() == url, 'unexpected server response')
                return stream.read(maximum + 1)
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def inventory():
    example = load(ROOT / 'example.json')
    guard = load(PACKAGE / 'block/guard.json')['objects']
    code = PACKAGE / 'sheetnormal/code'
    sources = {'ct.zarr': load(code / 'ct-files.json')['source'],
               'original': load(code / 'cases.json')['url']}
    jobs = {}
    for key in example['objects']:
        require(re.fullmatch(r'(?:original|ct\.zarr)/(?:[a-z0-9]+/)*(?:\d+|\.z(?:attrs|array|group))', key),
                'unexpected object key')
        group, tail = key.split('/', 1)
        url = sources[group].rstrip('/') + '/' + tail
        require(url.startswith(SOURCE) and 0 < guard[key]['bytes'] <= 2**21, 'unexpected source or size')
        jobs[key] = url, guard[key]['bytes'], guard[key]['sha256']
    require(len(jobs) == 35 and example['config']['keys_xyz'] == [[167, 128, 156]], 'unexpected fixture')
    return jobs, example


def stage(folder, cache):
    jobs, example = inventory()
    folder = folder.expanduser().resolve()
    require(not folder.is_relative_to(ROOT), 'use a directory outside this repository')
    folder.mkdir(parents=True, exist_ok=True)
    inputs = folder / 'input'
    inputs.mkdir(exist_ok=True)
    require(inputs.resolve() == inputs, 'unexpected cache link')

    def save(key):
        url, size, digest = jobs[key]
        path = inputs / key
        require(path.resolve() == path, 'unexpected object link')
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            require(path.is_file() and path.stat().st_size == size, 'wrong size for ' + key)
            raw = path.read_bytes()
        elif cache is not None:
            source = cache / key
            require(source.is_file() and source.stat().st_size == size, 'missing or wrong size for ' + key)
            raw = source.read_bytes()
        else:
            raw = download(url, size)
        require(len(raw) == size and hashlib.sha256(raw).hexdigest() == digest, 'wrong data for ' + key)
        if not path.exists():
            with path.open('xb') as out:
                out.write(raw)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(save, jobs))
    require({f.relative_to(inputs).as_posix() for f in inputs.rglob('*') if f.is_file()} == set(jobs),
            'unexpected files in the input folder')
    cfg = example['config']
    cfg['prediction_manifest'] = str(inputs / 'original/.zattrs')
    cfg['stream']['ct_locator'] = str(inputs / 'ct.zarr')
    config = folder / 'trace.json'
    require(config.resolve() == config, 'unexpected configuration link')
    if config.exists():
        require(load(config) == cfg, 'different configuration already present')
    else:
        with config.open('x', encoding='utf-8') as out:
            json.dump(cfg, out, indent=2)
            out.write('\n')
    print('Inputs verified. Local configuration:', config)


def check(report):
    example = load(ROOT / 'example.json')
    runs = load(report)['runs']
    require([r['build'] for r in runs] == ['reference', 'patched', 'patched', 'reference'], 'expected four launches')
    for run in runs:
        for name, value in example['expected'].items():
            require(run[name] == value, f"{name} differs from the recorded example in {run['build']}")
    print('All four runs agree with the recorded counts and compressed page.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--fetch', action='store_true', help='fetch missing objects from the public bucket')
    options.add_argument('--cache', type=Path, help='existing directory containing original/ and ct.zarr/')
    options.add_argument('--check', type=Path, help='check report.json from compare_builds.py')
    parser.add_argument('--out', type=Path, help='local working directory for the inputs and configuration')
    args = parser.parse_args()
    if args.check is not None:
        check(args.check)
    elif args.fetch or args.cache is not None:
        if not args.out:
            parser.error('use --out with --fetch or --cache')
        stage(args.out, args.cache)
    else:
        jobs, example = inventory()
        print(len(jobs), 'public objects,', sum(job[1] for job in jobs.values()), 'bytes')
        print('Source:', SOURCE)
        print('Data terms: https://scrollprize.org/data#licenses')
        print('Expected single-worker output:', example['expected'])


if __name__ == '__main__':
    main()
