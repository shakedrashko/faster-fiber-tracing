"""Draw both searches at every site, using only trace pages verified against control.json."""
from pathlib import Path
import argparse
from statistics import fmean
import sys
from small import ARCHIVE, HERE, read, verify

sys.path.insert(0, str(HERE.parent / 'viewer'))
from make_viewer import decoded, np


def render(pages):
    data = read(HERE / 'control.json')
    verify(data, ['U', 'E'], 2)
    modes = [('base', 'full', 'upstream', 85), ('limited', 'results', 'limited', 11)]
    stock = {m: read(ARCHIVE / 'capped' / (d + '.json'))['rows'] for m, d, _, _ in modes}
    frame = ['<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="1040" viewBox="0 0 1160 1040">',
             '<title>Native tracing time and the shared output at twelve sites</title>']
    navy, gray, teal = '#143640', '#50677b', '#007568'

    def rect(x, y, w, h, color):
        frame.append(f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" fill="{color}"/>')

    def label(x, y, val, sz=17, fill=navy, bold=False, anchor='start'):
        frame.append(f'<text x="{x}" y="{y}" font-size="{sz}" fill="{fill}" text-anchor="{anchor}" '
                     f'font-weight="{700 if bold else 400}">{val}</text>')

    def preview(x, y, center, paths):
        rect(x, y, 72, 57, navy)
        if not len(paths):
            label(x + 36, y + 34, 'Empty', 14, '#ffffff', anchor='middle')
            return
        # One common orthographic scale. Check that every projected sample fits.
        basis = np.array([[1., 0., -1.], [1., -2., 1.]])
        basis /= np.linalg.norm(basis, axis=1)[:, None]
        xy = (paths - center) @ basis.T * (54. / 768.)
        assert (np.abs(xy) < [35., 27.5]).all()
        xy += [x + 36, y + 28.5]
        d = ''.join(f'M{u:.2f},{v:.2f}L{a:.2f},{b:.2f}' for ((u, v), (a, b)) in xy)
        frame.append(f'<path d="{d}" fill="none" stroke="#94ece0" stroke-width="1.55" stroke-linecap="round"/>')

    rect(0, 0, 1160, 1040, '#f5f7f5')
    frame.append('<g font-family="Arial, sans-serif">')
    label(22, 40, 'All 12 sites matched upstream in both searches', 32, bold=True)
    label(22, 73, 'One tracing worker. Mean native seconds per site. The two searches use different time scales.', 21)
    for x, title, color in [(24, 'Upstream', gray), (178, 'Updated', teal)]:
        rect(x, 95, 26, 11, color)
        label(x + 34, 107, title, 19, color, True)
    label(329, 107, 'Each thumbnail shows the paths shared by the two builds for that search.', 19)
    label(22, 153, 'Site', 20, bold=True)
    for start, title in [(203, 'Full search'), (683, 'Capped search')]:
        label(start, 153, title, 21, bold=True)
        label(start + 456, 153, 'Speedup', 17, bold=True, anchor='end')
    for i, site in enumerate(data['sites']):
        y = 167 + i * 67
        name, area = site.split('-')
        if not i % 2:
            rect(12, y, 1136, 67, '#e7eeec')
        label(22, y + 29, name, 19, bold=True)
        label(22, y + 51, area, 17, gray)
        for start, (mode, folder, tag, maximum) in zip([203, 683], modes):
            rows = [r for r in data['rows'] if r['site'] == site and r['method'] == mode]
            r, = [a for a in stock[mode] if a['site'] == site and a['version'] == tag and a['cycle'] == 0]
            assert len(rows) == 4 and all(x['pages'] == r['pages'] for x in rows)
            points = decoded(pages / folder / r['part'], r)
            bounds = np.array(r['read']['config']['box_base_xyz'])
            assert (np.diff(bounds, axis=0) == 768).all()
            preview(start, y + 5, bounds.mean(axis=0), points)
            a, b = [fmean(z['times']['wall_seconds'] for z in rows if z['build'] == build) for build in 'UE']
            for offset, n, color in [(14, a, gray), (39, b, teal)]:
                assert 0 < n < maximum
                rect(start + 86, y + offset, 223 * n / maximum, 12, color)
                label(start + 374, y + offset + 13, f'{n:.2f}', 18, color, True, 'end')
            label(start + 456, y + 40, f'{a/b:.2f}x', 20, navy, True, 'end')
    label(22, 1000, 'All eight tile files at each site matched upstream in each search. The middle MANB site retained no paths.', 18)
    label(22, 1026, 'Vesuvius Challenge data and predictions. The thumbnails show the computed paths in an oblique view.', 17, gray)
    frame.append('</g></svg>')
    return '\n'.join(frame) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pages', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    chart = render(args.pages)
    with args.out.open('x', encoding='utf-8', newline='\n') as out:
        out.write(chart)
