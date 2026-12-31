"""Compare alternative paths to verified single-worker paths including tiny geometry changes."""
from long_modes import *
import controls
sys.path.insert(0,str(D.parent/'sources'))
import shape as geom
def main(profile):
    if profile=='short':
        f,=sorted((BASE/'controls').glob('controls-*.json'))
        d=read(f)
        check=controls.review
    else:
        f,=[x for x in (D/'reports').glob('long-controls-*.json') if read(x)['complete']]
        d=read(f)
        check=review
    ref=BASE/'reports'/d['base']
    check(d,ref)
    points={}
    for r in read(ref)['rows']:
        if r['version']=='reference' and r['mode']=='main' and r['probe']:
            points[r['site']]={'base':geom.pieces(r,BASE/'cache'/ref.stem/r['part'])}
    for r in d['rows']:
        if not r['probe']:continue
        key=r['trial']
        if profile=='long':
            path=D/'pages'/f.stem/(key+'.msgpack.zst')
            k=next(iter(r['pages']))
            out=geom.page_data(path,dict(pages={path.name:r['pages'][k]}))
            require(len(out)==r['read']['records'] and sum(map(len,out))==r['read']['vertices'],'records')
        else:out=geom.pieces(r,D/'pages'/f.stem/r['part'])
        points[r['site']][key]=out
    data=dict(inputs={x.name:sha(x) for x in [P(__file__),P(geom.__file__),f,ref]},profile=profile,
              analysis=geom.assess(points,1.),sensitivity=geom.assess(points,.5))
    for m,t in data['analysis']['totals'].items():
        delta=[]
        for key in ('ref_to_output','output_to_ref'):
            a=t[key]['fraction'];b=data['sensitivity']['totals'][m][key]['fraction']
            delta.extend(abs(x-y) for x,y in zip(a,b))
        fmt=lambda z:' '.join('%.3f'%(v*100) for v in t[z]['fraction'])
        print(m,t['exact_sequences'],fmt('ref_to_output'),fmt('output_to_ref'),'diff_pp=%.4f'%(100*max(delta)))
    rp.write(D/(profile+'-geometry.json'),data)
if __name__=='__main__':
    require(sys.argv[1] in ('short','long') and __debug__,'profile')
    geom.tests()
    main(sys.argv[1])
