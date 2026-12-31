"""Render an XZ projection of the fixed central slab using the recorded pages."""
from pathlib import Path
import argparse
import base64
import sys
import json

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'viewer'))
from make_viewer import np, clip, classify, decoded


def time_label(t):
    m, s = divmod(round(t), 60)
    return f'{m}m {s:02d}s'


def projected(points, center, width, depth):
    scale = np.array([1., width/depth, 1.])
    return clip((points-center)*scale, np.zeros(3), width) / scale + center


def draw(record, pages, width=1024, depth=160):
    doc = json.loads(record.read_bytes())
    assert doc['order'] in ('EUUE', 'EDDE')
    full = doc['mode'] == 'base'
    method = 'Full search' if full else 'Capped search'
    reference = 'Upstream' if doc['order'][1] == 'U' else 'First patch'
    order = [1, 2, 3]
    rows = [doc['rows'][i] for i in order]
    box = np.array(rows[0]['effective']['stream']['box_base_xyz'])
    center = box.mean(axis=0)
    assert np.all(box[1]-box[0] == 2048)
    ink, blue, gold = '#132f44', '#11776e', '#cd490a'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1230" height="560" viewBox="0 0 1230 560" '
           'role="img" aria-labelledby="title desc">',
           f'<title id="title">{method} on PHercParis4</title>',
           f'<desc id="desc">Two {reference.lower()} runs and the update, projected onto XZ. '
           'Orange marks segments missing an aligned match in the first run.</desc>',
           '<rect width="1230" height="560" rx="14" fill="#f4f7f5"/>',
           f'<g font-family="Arial, sans-serif" fill="{ink}">']

    def label(x, y, size, text, weight=400, color=ink):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{text}</text>')

    label(24, 37, 23, f'PHercParis4   /   {method}', 700)
    label(1206-456, 36, 17, f'Central XZ view   ·   {width} × {width} voxels   ·   depth {depth}')
    reference_data = decoded(pages / rows[0]['part'], rows[0])
    for i, r in enumerate(rows):
        left = 24 + 400*i
        tag = [reference, reference + ' repeat', 'Updated search'][i]
        label(left, 80, 21, tag, 700)
        label(left+285, 80, 21, time_label(r['elapsed']), 700, blue)
        data = reference_data if i == 0 else decoded(pages / r['part'], r)
        slab = projected(data, center, width, depth)
        assert len(slab)
        screen = (slab-center)[:, :, [0, 2]] * (380./width) + np.array([left+190, 284])
        assert np.all((screen >= [left-.001, 94-.001]) & (screen <= [left+380.001, 474.001]))
        flags = np.zeros(len(screen), dtype=bool)
        if i:
            result = classify(slab, reference_data, width)
            flags = np.unpackbits(np.frombuffer(base64.b64decode(result['mark']), dtype='u1'),
                                  bitorder='little')[:len(slab)] > 0
            assert flags.sum() == result['marked']
        svg.append(f'<rect x="{left}" y="94" width="380" height="380" fill="#fff" stroke="#c1d7d1"/>')
        for mask, color, stroke in [(~flags, blue, 1.35), (flags, gold, 2.65)]:
            selected = screen[mask].reshape(-1, 4)
            if not len(selected):
                continue
            d = ''.join(f'M{x:.1f} {y:.1f}L{u:.1f} {v:.1f}' for x, y, u, v in selected)
            svg.append(f'<path d="{d}" stroke="{color}" stroke-width="{stroke}" '
                       'stroke-linecap="round" fill="none"/>')
        label(left, 502, 17, f'{r["pieces"]:,} pieces in the full region')
        print(tag, 'shown segments', len(screen), 'marked', int(flags.sum()))
    svg.append(f'<path d="M24 536h29" stroke="{gold}" stroke-width="5" stroke-linecap="round"/>')
    label(66, 542, 17, 'No aligned match within 4 voxels in the left run')
    label(748, 542, 17, 'Times cover all 64 tiles. The views show a crop.')
    return '\n'.join(svg + ['</g>', '</svg>', ''])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ['record', 'pages', 'out']:
        p.add_argument('--'+key, type=Path, required=True)
    opt = p.parse_args()
    raw = draw(opt.record, opt.pages)
    with opt.out.open('x', encoding='utf-8', newline='\n') as f:
        f.write(raw)
