"""Measure schedule-sensitive geometry in the two admission tests."""
from trial import *
from review import merge,same
REPORT=HERE/'distances.json'
def pairings(d,n):
    a,b=[[i for i,r in enumerate(d['rows']) if r['threads']==n and r['method']==m] for m in (A,B)]
    return dict(upstream=[tuple(a)],extended=[tuple(b)],cross=list(itertools.product(a,b)))
def sources():
    return {f.name:sha(f) for f in [DATA,HERE/'distances.py',launch.D/'geometry.py',launch.D/'review.py',
        HERE.parent/'sources/shape.py']}
def calculate(d):
    import geometry as g
    g.geometry.tests()
    t=[]
    for r in d['rows']:
        folder=HERE/'pages'
        if folder.exists():t.append(g.parts(r,folder))
        else:
            root=HERE/d['group']/r['part']/'out/tiles'
            pts=g.geometry.pieces(dict(r,read=dict(records=r['pieces'],vertices=r['points'])),root)
            seg=g.geometry.segments(pts)
            assert same(float(seg[-1].sum()),r['length'])
            t.append(seg)
    scores={}
    for n in (8,2):
        scores[str(n)]={k:{'%d-%d'%(i,j):g.compare(t[i],t[j],1.) for i,j in v}
                        for k,v in pairings(d,n).items()}
    return dict(stamps=sources(),cosine=.8,tolerances=[1,4,8],sample_step=1,scores=scores)
def evaluate(d,obs):
    assert d['result']==check(d) and obs['stamps']==sources()
    assert (obs['tolerances'],obs['sample_step'],obs['cosine'])==([1,4,8],1,.8)
    out={}
    for n in (8,2):
        p=obs['scores'][str(n)]
        gaps={}
        for k,v in pairings(d,n).items():
            assert set(p[k])=={'%d-%d'%(i,j) for i,j in v}
            for i,j in v:
                pair=p[k]['%d-%d'%(i,j)]
                assert same(pair['forward'][0],d['rows'][i]['length'])
                assert same(pair['backward'][0],d['rows'][j]['length'])
            gaps[k]=[x*100 for x in merge(p[k],'both')['fraction']]
        delta=gaps['cross'][1]-gaps['upstream'][1]
        clock=d['result'][str(n)]['timing']['command']
        out[str(n)]=dict(gap_pct=gaps,extra_pp=delta,meets_criteria=delta<=5 and clock['ratio']>2 and min(clock['pairs'])>1)
    return out
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['run'],['check'])
    d=read(DATA)
    if sys.argv[1]=='run':
        q=calculate(d)
        q['result']=evaluate(d,q)
        rp.write(REPORT,q)
    q=read(REPORT)
    assert evaluate(d,q)==q['result']
    print(q['result'])
