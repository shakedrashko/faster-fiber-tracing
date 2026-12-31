"""Compare staying with full search against switching configurations at similar cost."""
from run_region import *
from report import merge, same
import report, itertools
TARGET = D/'searches.json'
REF=(1,2)
NEW=(0,3)
COMPARISONS={'capped_upstream':REF,'capped_patched':NEW}

def inputs():
    paths=[P(__file__),D/'SEARCH.md',D/'report.py',D/'run_region.py',
           BASE/'block/geometry.py',BASE/'block/crossings.py',BASE/'sources/shape.py']
    for m0 in CHANNELS:
        paths.extend(D/(q+m0+'.json') for q in ('','quality-'))
    return {p.name:sha(p) for p in paths}

def get(mode):
    report.OUT=D/(mode+'.json')
    report.PROOF=D/('import-'+mode+'.json')
    doc=read(report.OUT)
    a=read(D/('quality-'+mode+'.json'))
    assert a['result']==report.summarize(doc,a)
    return doc,a

def compare():
    import geometry as g
    import crossings as c
    c.BOX=BOX
    assert tuple(c.MID)==tuple(MID)
    docs=[get(mode) for mode in ('base','limited')]
    seg,ev={},{}
    for (doc,a),jobs in zip(docs,[REF,REF+NEW]):
        for j in jobs:
            row=doc['rows'][j]
            folder=D/'pages'/doc['mode']/row['part']
            if not folder.exists():folder=D/doc['group']/row['part']/'out/tiles'
            assert set(row['pages'])=={q.name for q in folder.glob('*.msgpack.zst')}
            assert all(sha(folder/k)==v for k,v in row['pages'].items())
            t=g.geometry.pieces(dict(row,read=dict(records=row['pieces'],vertices=row['points'])),folder)
            label=(doc['mode'],j)
            seg[label]=g.geometry.segments(t)
            ev[label]=c.crossings(t)
            assert list(map(len,ev[label]))==a['counts'][j]
    obs={}
    for kind,ids in COMPARISONS.items():
        samples={}
        for i,j in itertools.product(REF,ids):
            first,second=('base',i),('limited',j)
            line={str(h):g.compare(seg[first],seg[second],h) for h in (1.,.5)}
            axes=[c.match(x,y) for x,y in zip(ev[first],ev[second])]
            samples[f'{i}-{j}']={'paths':line,'crossings':axes}
            print(kind,i,j,flush=True)
        obs[kind]=samples
    return dict(inputs=inputs(),observations=obs)

def summarize(record):
    assert record['inputs']==inputs()
    a,x=get('base')
    b,y=get('limited')
    assert a['build']==b['build']
    assert all(a['extra'][k]==v for k,v in b['extra'].items())
    c=a['rows'][0]['effective']
    expected_fast=dict(c,trace=dict(c['trace'],lazy_lookahead=True,sampling_window_voxels=24))
    assert b['rows'][0]['effective']==expected_fast
    assert all(r['summary']['seed_candidates']==78680 for d in (a,b) for r in d['rows'])
    assert set(record['observations'])==set(COMPARISONS)
    def stats(v):
        return [v['gaps'][1],v['unmatched'][1]]
    def detail(lines,axes):
        count=0
        hit=[0]*3
        for q in axes:
            count+=q['left']+q['right']
            u,v,w=q['matches']
            assert 0<=u<=v<=w<=min(q['left'],q['right'])
            hit=[n+k for n,k in zip(hit,q['matches'])]
        return dict(gaps=merge(lines,'both')['fraction'],unmatched=[1-2*k/count for k in hit])
    def spread(entries):
        return [[min(u),max(u)] for u in zip(*(stats(row) for row in entries))]
    same_mode=x['result']['pairs']
    result={k:{f:v[f] for f in ('gaps','unmatched')} for k,v in
            [('full_repeat',same_mode['repeat_reference']),('full_patched',same_mode['cross'])]}
    old=x['observations']['cross']
    result['full_patched']['ranges']=spread(detail({k:v},old['crossings'][k]) for k,v in old['paths']['1.0'].items())
    for group,ids in COMPARISONS.items():
        s=record['observations'][group]
        assert set(s)=={f'{i}-{j}' for i,j in itertools.product(REF,ids)}
        rows={}
        for name,v in s.items():
            i,j=map(int,name.split('-'))
            assert set(v['paths'])=={'1.0','0.5'} and len(v['crossings'])==3
            for axis,t in enumerate(v['crossings']):
                assert t['left']==x['counts'][i][axis] and t['right']==y['counts'][j][axis]
            for pair in v['paths'].values():
                assert same(pair['forward'][0],a['rows'][i]['length']) and same(pair['backward'][0],b['rows'][j]['length'])
                merge({'pair':pair},'both')
            rows[name]=detail({name:v['paths']['1.0']},v['crossings'])
        out=detail({k:v['paths']['1.0'] for k,v in s.items()},(a0 for v in s.values() for a0 in v['crossings']))
        half=merge({k:v['paths']['0.5'] for k,v in s.items()},'both')['fraction']
        out['sensitivity_pp']=max(abs(v-w)*100 for v,w in zip(half,out['gaps']))
        out['ranges']=spread(rows.values())
        result[group]=out
    result['both_smaller']=all(a0<b0 for a0,b0 in zip(stats(result['full_patched']),stats(result['capped_upstream'])))
    return result

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['run'],['check'])
    if sys.argv[1]=='run':
        assert not TARGET.exists()
        q=compare()
        q['result']=summarize(q)
        rp.write(TARGET,q)
    data=read(TARGET)
    assert data['result']==summarize(data)
    print(data['result'])
