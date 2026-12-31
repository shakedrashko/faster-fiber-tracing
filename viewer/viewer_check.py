"""Check the offline preview against the timed records and its generated figure. Standard library."""
from pathlib import Path
from base64 import b64decode
from struct import iter_unpack
from html import escape
import json, hashlib, sys
ROOT=Path(__file__).resolve().parent
DATA=ROOT.parent/'reproduction'
def load(p):
    return json.loads(p.read_bytes())
def read_viewer():
    page=(ROOT/'review.html').read_text('utf8')
    text=page.split('<script type="application/json" id="scenes">')[1].split('</script>')[0]
    return json.loads(text),text
def source_rows():
    full=load(DATA/'region/base.json')['rows']
    limited=load(DATA/'region/limited.json')['rows']
    yield 'paris',dict(u=full[1],d=full[0],r=full[2],l=limited[1],p=limited[0])
    records={}
    for f,methods in [('full',{'upstream':'u','patched':'d'}),('results',{'limited':'l','extended':'p'})]:
        for r in load(DATA/'capped'/(f+'.json'))['rows']:
            if r['cycle']==0:
                k=methods[r['version']]
                site=records.setdefault(r['site'],{})
                assert k not in site
                site[k]=r
    yield from sorted(records.items())
def unpack(item):
    data=b64decode(item['xyz'],validate=True)
    assert len(data)==12*item['count']
    return list(iter_unpack('<6H',data))
def metrics(pair):
    a,b=pair['left'],pair['right']
    d=a['length']+b['length']
    return (a['unmatched']+b['unmatched'])/d if d else None
def verify(scenes):
    assert len(scenes)==13
    for scene,(key,runs) in zip(scenes,source_rows(),strict=True):
        assert scene['id']==key and scene['large']==(key=='paris')
        assert set(scene['runs'])==set(runs)
        assert scene['edge']==(1024 if key=='paris' else 768)
        for k,r in runs.items():
            v=scene['runs'][k]
            assert v['time']==(r['elapsed'] if key=='paris' else r['summary']['wall_seconds'])
            assert v['paths']==r['summary']['pieces']
            assert all(max(seg)<4096 for seg in unpack(v))
        assert set(scene['pairs'])==({'ud','lp','ul','ur'} if key=='paris' else {'ud','lp','ul'})
        for names,pair in scene['pairs'].items():
            a,b=names
            original,other=runs[a]['pages'],runs[b]['pages']
            assert set(original)==set(other) and len(original)==pair['pages']
            assert pair['identical']==(original==other)
            assert pair['same']==sum(other[k]==v for k,v in original.items())
            for side,k in [('left',a),('right',b)]:
                r=scene['runs'][k]
                stat=pair[side]
                bits=b64decode(stat['mark'],validate=True)
                assert len(bits)==(r['count']+7)//8
                assert 0<=stat['marked']==sum(z.bit_count() for z in bits)<=r['count']
                assert 0<=stat['unmatched']<=stat['length']
                assert (stat['length']>0)==bool(r['count'])
                assert (stat['unmatched']>0)==bool(stat['marked'])
            if pair['identical']:
                assert scene['runs'][a]['xyz']==scene['runs'][b]['xyz']
                assert metrics(pair) in (0,None)
            if key!='paris' and names in ('ud','lp'):assert pair['same']==8
    print('Verified 13 regions, 53 runs and 40 comparisons against the recorded timings, piece counts and page hashes.')
def preview(records):
    # Same two gap examples for all three columns. XZ view as in the interactive viewer.
    out=['<svg width="1152" height="790" viewBox="0 0 1152 790" xmlns="http://www.w3.org/2000/svg">',
         '<rect width="1152" height="790" fill="#f5f6f2"/>','<g font-family="Arial, sans-serif" fill="#102f36">']
    def label(x,y,s,size=20,bold=False,color='#102f36'):
        out.append(f'<text x="{x}" y="{y}" font-weight="{700 if bold else 400}" font-size="{size}" fill="{color}">{escape(s)}</text>')
    label(28,41,'Does a faster run follow the same fibers?',31,True)
    label(28,75,'Two sites with the largest full vs capped differences among 12 sites. One tracing worker, XZ view.',20)
    for c,t in enumerate(('Upstream full','Patched full','Upstream capped')):
        label(28+c*369,117,t,23,True)
    ranked=sorted((s for s in records if not s['large']),key=lambda s:-(metrics(s['pairs']['ul']) or 0))
    for i,s in enumerate(ranked[:2]):
        y=135+i*287
        for j,k in enumerate('udl'):
            x=28+369*j
            r=s['runs'][k]
            out.append(f'<rect x="{x}" y="{y}" width="356" height="270" fill="#0c2331" rx="6"/>')
            label(x+13,y+28,s['name'] if j==0 else ('8/8 pages identical' if j==1 else f"{100*metrics(s['pairs']['ul']):.1f}% unmatched"),19,True,'#e0f4ee')
            label(x+265,y+28,f"{r['time']:.2f} s",18,True,'#b3d5d7')
            lines=[[],[]]
            mask=b64decode(s['pairs']['ul']['right']['mark'])
            for n,(a,b,c,d,e,f) in enumerate(unpack(r)):
                px=lambda t:x+178+(t/4095-.5)*215
                py=lambda t:y+45+t/4095*215
                m=(mask[n//8]>>(n%8))&1 if j==2 else 0
                lines[m].append(f'M{px(a):.2f} {py(c):.2f}L{px(d):.2f} {py(f):.2f}')
            for segments,stroke,width in zip(lines,('#89d7d7','#ff9d4b'),(2.3,3.2)):
                if segments:out.append(f'<path d="{" ".join(segments)}" fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round"/>')
    label(28,739,'Orange marks capped segments with an unmatched sample. Percentages count length in both directions.',19)
    label(28,768,'Times show the first timed run. All 12 sites and both search settings are in the offline viewer.',19)
    out.extend(['</g>','</svg>'])
    return '\n'.join(out)+'\n'
def main():
    assert __debug__
    scenes,source=read_viewer()
    verify(scenes)
    svg=preview(scenes)
    if sys.argv[1:]==['--render']:
        (ROOT/'examples.svg').write_text(svg,encoding='utf-8',newline='\n')
        return
    assert (ROOT/'examples.svg').read_bytes()==svg.encode()
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        digest,name=line.split('  ')
        assert Path(name).name==name
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest
    if len(sys.argv)>1:
        assert len(sys.argv)==2 and Path(sys.argv[1]).read_text()==source
        print('Scene data rebuilt from native pages match the viewer exactly.')
    print('Offline viewer and SVG verified. Use regenerated scene data to check the native-page calculation.')
if __name__=='__main__':main()
