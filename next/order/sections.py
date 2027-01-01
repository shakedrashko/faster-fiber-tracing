"""Compare CT sections with one shared trace at each of six fixed sites.

Generate the figure from the pinned upstream pages for six_cap.json and the
corresponding level-2 CT chunks. Files are verified before use. Requires
NumPy, SciPy, Pillow, numcodecs and msgpack. Use Python without -O.
"""
import argparse
import base64
from io import BytesIO
import hashlib
import json
from pathlib import Path
from itertools import product
import numpy as np
from scipy.ndimage import map_coordinates
from numcodecs import Zstd
from PIL import Image, ImageDraw, ImageFont
try:
    import msgpack
except ImportError:
    from pip._vendor import msgpack

HERE = Path(__file__).resolve().parent
INDEX = HERE.parents[1] / 'reproduction/sources/inputs-scan1.json'


def read(path):
    return json.loads(path.read_bytes())


def verified(path, sha):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha, path
    return data


def ct_cube(root, item, center):
    def fetch(key):
        return verified(root / key, item['files'][key]['sha256'])

    meta = json.loads(fetch('ct.zarr/2/.zarray'))
    assert meta['chunks'] == [128] * 3 and meta['dtype'] == '|u1' and meta['order'] == 'C'
    assert meta['compressor'] is None and not meta['filters'] and meta['dimension_separator'] == '/'
    datasets = json.loads(fetch('ct.zarr/.zattrs'))['multiscales'][0]['datasets']
    scale, = [v for v in datasets if v['path'] == '2']
    assert scale['coordinateTransformations'] == [{'type': 'scale', 'scale': [4, 4, 4]}]
    assert not (center % 512).any()
    cube = np.empty((256,) * 3, np.uint8)
    for delta in product((0, 1), repeat=3):
        address = center[::-1] // 512 + delta - 1
        key = 'ct.zarr/2/' + '/'.join(map(str, address))
        dst = tuple(slice(i * 128, (i + 1) * 128) for i in delta)
        cube[dst] = np.frombuffer(fetch(key), dtype=np.uint8).reshape((128,) * 3)
    return cube


def traces(pages, row, center):
    lines = []
    for key, sha in sorted(row['pages'].items()):
        raw = verified(pages / key, sha)
        tile = msgpack.unpackb(Zstd().decode(raw), raw=False)
        assert tile['version'] == 2 and tile['coordinate_units'] == 'base_voxels'
        for piece in tile['pieces']:
            p = np.asarray(piece['points_base'], float)
            assert np.isfinite(p).all() and len(p) >= 48 and p.shape[1] == 3
            lines.append(p)
    assert len(lines) == row['pieces'] and sum(map(len, lines)) == row['points']
    return sorted(lines, key=lambda q: np.linalg.norm(q[len(q) // 2] - center))


def section(cube, path, center):
    # Choose an oblique plane, without changing the native trace. X follows
    # the local chord. Y shows the largest local CT variation normal to it.
    i = len(path) // 2
    origin = path[i]
    u = path[i + 10] - path[i - 10]
    u /= np.linalg.norm(u)
    offset = (origin - center) / 4 + 128
    slices = tuple(slice(a - 8, a + 9) for a in offset[::-1].round().astype(int))
    region = cube[slices].astype(float)
    assert region.shape == (17,) * 3
    g = np.stack(np.gradient(region)[::-1], axis=-1).reshape(-1, 3)
    g -= (g @ u)[:, None] * u
    v = np.linalg.eigh(g.T @ g)[1][:, -1]
    if v[np.argmax(abs(v))] < 0:
        v = -v
    w = np.cross(u, v)
    basis = np.stack([u, v, w])
    assert np.allclose(basis @ basis.T, np.eye(3))
    y, x = np.mgrid[-80:81, -208:209]
    coords = offset + (x[..., None] * u + y[..., None] * v) / 4
    assert coords.min() >= 0 and coords.max() <= 255
    values = map_coordinates(cube, coords.transpose(2, 0, 1)[::-1], order=1, output=float)
    low, high = np.percentile(values, (1, 99))
    assert low < high
    panel = Image.fromarray(np.clip((values - low) * 255 / (high - low), 0, 255).astype('uint8')).convert('RGB')
    target = panel.copy()
    pen = ImageDraw.Draw(target)
    pts = (path - origin) @ basis.T
    # Clip each line to +/-8 base voxels of the plane before projecting.
    lines = []
    for a, b in zip(pts, pts[1:]):
        if min(a[2], b[2]) > 8 or max(a[2], b[2]) < -8:
            continue
        left, right = 0., 1.
        if a[2] != b[2]:
            l, r = sorted((s - a[2]) / (b[2] - a[2]) for s in (-8, 8))
            left, right = max(left, l), min(right, r)
        assert 0 <= left <= right <= 1
        lines.append([tuple((a + t * (b - a))[:2] + [208, 80]) for t in (left, right)])
    assert lines
    for width, color in [(5, '#092e38'), (3, '#25fbd5')]:
        for line in lines:
            pen.line(line, fill=color, width=width)
    coords = np.array(lines).reshape(-1, 4).round(2).tolist()
    return panel, target, coords


def dataset():
    manifest = read(HERE.parent / 'inventory.json')
    rec = json.loads(verified(HERE / 'six_cap.json', manifest['order/six_cap.json']))
    scans = json.loads(verified(INDEX, rec['inputs']))['scrolls']
    assert len(scans) == 6 and not rec['omitted'] and rec['mode'] == 'limited'
    return scans, rec


def sources(args):
    scans, rec = dataset()
    count = 0
    for name, item in sorted(scans.items()):
        baseline, = [r for r in rec['rows'] if r['site'] == name and r['build'] == 'U1']
        if args.case:
            report = read(args.case / 'report.json')
            if name != report['site']:
                continue
            assert report['record'] == hashlib.sha256((HERE / 'six_cap.json').read_bytes()).hexdigest()
            assert report['observed']['pages'] == baseline['pages']
            assert not any(report['comparison'][k] for k in ('different_counts', 'different_pages'))
            root, pages = args.case / 'input', args.case / 'run/out/tiles'
        else:
            root, pages = args.inputs / name, args.pages / baseline['part']
        center = np.array(item['sites']['low']['center_xyz'])
        cube = ct_cube(root, item, center)
        paths = traces(pages, baseline, center)
        count += 1
        yield name, baseline, center, cube, paths
    assert count == (1 if args.case else 6)


def explorer(args):
    scenes = {}
    for name, row, center, cube, paths in sources(args):
        scenes[name] = []
        for path in paths:
            plain, _, lines = section(cube, path, center)
            # Preserve the end samples and the center in a 209 x 81 thumbnail.
            grid = Image.fromarray(np.asarray(plain)[::2, ::2, 0])
            stream = BytesIO()
            grid.save(stream, format='PNG')
            scenes[name].append(dict(png=base64.b64encode(stream.getvalue()).decode('ascii'),
                                     points=len(path), xyz=path[len(path) // 2].round(1).tolist(), lines=lines))
        print(name, len(paths), 'verified pieces')
    template = (HERE / 'explore.tpl').read_text(encoding='utf-8')
    raw = json.dumps(scenes, separators=(',', ':'), allow_nan=False)
    assert '<' not in raw and template.count('_SECTIONS_') == 1
    with args.html.open('xb') as f:
        f.write(template.replace('_SECTIONS_', raw).encode('utf-8'))


def render(args):
    scans, rec = dataset()
    image = Image.new('RGB', (1092, 1226), '#f3f7f5')
    draw = ImageDraw.Draw(image)

    def text(x, y, val, px=19, strong=False, color='#103b42'):
        font = ImageFont.truetype(str(args.bold if strong else args.regular), px)
        assert x + draw.textlength(val, font=font) < image.width
        draw.text((x, y), val, fill=color, font=font)

    text(22, 12, 'Six scrolls, three builds, identical paths at each site', 32, True)
    text(22, 59, 'Capped search', 20, True)
    text(223, 59, 'Oblique CT section', 20, True)
    text(652, 59, 'Same section with the shared path', 20, True)
    for j, (name, item) in enumerate(sorted(scans.items())):
        rows = [r for r in rec['rows'] if r['site'] == name]
        assert len(rows) == 3 and {r['build'] for r in rows} == {'U1', 'E1', 'O4'}
        row, = [r for r in rows if r['build'] == 'U1']
        assert len(row['pages']) == 8 and all(r['pages'] == row['pages'] for r in rows)
        center = np.array(item['sites']['low']['center_xyz'])
        cube = ct_cube(args.inputs / name, item, center)
        path = traces(args.pages / row['part'], row, center)[0]
        plain, overlay, _ = section(cube, path, center)
        top = 93 + j * 172
        image.paste(plain, (223, top))
        image.paste(overlay, (652, top))
        text(22, top + 18, name, 22, True)
        text(22, top + 56, str(row['pieces']) + ' pieces total')
        text(22, top + 84, f"{row['points']:,} points")
        text(22, top + 112, '8 matching tiles', 18, True, '#00675c')
        print(name, 'middle sample xyz', path[len(path) // 2].round(1))
    text(22, 1138, 'Upstream, updated and four-worker ordered runs wrote identical tiles at each site.', 21, True)
    text(22, 1176, 'Each view spans 416 base voxels. The overlay projects only the parts within 8 voxels of the plane.', 19)
    with args.output.open('xb') as f:
        image.save(f, format='PNG')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('checks are required')
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('inputs', 'pages', 'output', 'regular', 'bold', 'case', 'html'):
        parser.add_argument('--' + arg, type=Path)
    args = parser.parse_args()
    if args.case:
        if not args.html or args.output or args.inputs or args.pages:
            parser.error('use --case with --html for one matching local replay')
    elif not args.pages or not args.inputs:
        parser.error('supply --pages and --inputs to render all six sites')
    if args.output:
        if not args.bold or not args.regular:
            parser.error('supply two TrueType fonts for the summary')
        render(args)
    if args.html:
        explorer(args)
    if not (args.output or args.html):
        parser.error('choose --output for a PNG or --html for a local viewer')
