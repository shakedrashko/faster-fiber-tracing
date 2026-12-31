"""Compare recorded trace paths and crossings, then check all four import records."""
from connected import *
from review import merge,same
B0=ROOT/'block'
PROOF=D/'roundtrip.json'
REPORT=D/'box-quality.json'
GROUPS={'repeat_reference':[(0,3)],'repeat_extended':[(1,2)],'cross':[(0,1),(0,2),(3,1),(3,2)]}
def inputs():
    return {f.name:sha(f) for f in (P(__file__),OUT,B0/'geometry.py',B0/'crossings.py',
                B0/'review.py',ROOT/'sources/shape.py',B0/'CROSSINGS.md',D/'CONNECTED.md')}
def imports(doc):
    a=read(PROOF)
    assert a['source']==sha(OUT) and a['script']==sha(D/'import_box.py') and a['checker']==sha(B0/'read_stage.py')
    assert a['pin']==rp.PIN and a['locator']==read(rp.HERE/'ct-files.json')['source'].rstrip('/')
    assert a['modules']==dict(wgraph='9327fdc74831f7a5efb94b18dcae580ea0884619',
        fiber_stream_import='de1388d9387450cee4e4d6f75b3487bdc1aceff1',
        fiber_store='be7e47e9c2da163242502a2c1e909afbc9bf5992',open_data='bb1f7de550e07971999a7194a0f627452bc1201a')
    assert len(a['rows'])==len(doc['rows'])==4
    for i,(r,t) in enumerate(zip(doc['rows'],a['rows'])):
        assert t['job']==r['part'] and t['method']==r['method'] and t['cycle']==i//2
        assert t['frame']=='20260411134726' and t['key']==r['identity'] and t['page_set']==measure.digest(r['pages'])
        assert t['fibers']==r['pieces'] and t['points']==r['points'] and same(t['length'],r['length'])
        assert all(measure.hs(t[k]) for k in ('records','run_sha','locator_copy_sha'))
        assert t['run_sha']!=t['locator_copy_sha'] and sum(t['crossings'].values())==r['crossing']
    return dict(digest=sha(PROOF),fibers=sum(r['fibers'] for r in a['rows']),points=sum(r['points'] for r in a['rows']),
                spanning=sum(r['crossing'] for r in doc['rows']))
def analyze(doc):
    import geometry as geo
    import crossings as cr
    cr.tests()
    geo.geometry.tests()
    seg=[];ev=[]
    for r in doc['rows']:
        path=D/'box'/r['part']
        if not path.exists():path=B0/doc['group']/r['part']/'out/tiles'
        assert set(r['pages'])=={q.name for q in path.glob('*.msgpack.zst')}
        pts=geo.geometry.pieces(dict(r,read=dict(records=r['pieces'],vertices=r['points'])),path)
        seg.append(geo.geometry.segments(pts))
        assert same(float(seg[-1][-1].sum()),r['length'])
        ev.append(cr.crossings(pts))
    values={}
    for k,pairs in GROUPS.items():
        paths={}
        for h in (1.,.5):
            paths[str(h)]={'%02d-%02d'%(i,j):geo.compare(seg[i],seg[j],h) for i,j in pairs}
        cross={'%02d-%02d'%(i,j):[cr.match(x,y) for x,y in zip(ev[i],ev[j])] for i,j in pairs}
        values[k]=dict(paths=paths,crossings=cross)
        print(k,merge(paths['1.0'],'both')['fraction'],cr.pool(t for v in cross.values() for t in v),flush=True)
    return dict(inputs=inputs(),observations=values,counts=[list(map(len,q)) for q in ev],
                thresholds=[1,4,8],cosine=.8,cross_thresholds=[4,8,16])
def summarize(doc,a):
    assert doc['result']==verify(doc) and a['inputs']==inputs()
    assert a['thresholds']==[1,4,8] and a['cosine']==.8 and a['cross_thresholds']==[4,8,16]
    assert set(a['observations'])==set(GROUPS)
    counts=a['counts']
    assert len(counts)==4 and all(len(q)==3 for q in counts)
    stats={}
    for k,pairs in GROUPS.items():
        q=a['observations'][k]
        names={'%02d-%02d'%v for v in pairs}
        assert set(q['paths'])=={'1.0','0.5'} and set(q['crossings'])==names
        values={}
        for step,s in q['paths'].items():
            assert set(s)==names
            for j,t in s.items():
                u,v=map(int,j.split('-'))
                assert same(t['forward'][0],doc['rows'][u]['length']) and same(t['backward'][0],doc['rows'][v]['length'])
            values[step]=merge(s,'both')['fraction']
        matched=[0,0,0];events=0
        for j,axes in q['crossings'].items():
            u,v=map(int,j.split('-'))
            assert len(axes)==3
            for l,t in enumerate(axes):
                m,n=t['left'],t['right']
                assert m==counts[u][l] and n==counts[v][l]
                x,y,z=t['matches']
                assert 0<=x<=y<=z<=min(m,n)
                events+=m+n
                matched=[a0+b0 for a0,b0 in zip(matched,t['matches'])]
        stats[k]=dict(gaps=values['1.0'],max_change_pp=100*max(abs(a0-b0) for a0,b0 in zip(*values.values())),
              events=events,matched=matched,unmatched=[1-2*m/events if events else None for m in matched])
    pp=100*(stats['cross']['gaps'][1]-stats['repeat_reference']['gaps'][1])
    return dict(pairs=stats,delta_pp=pp,pass_plan=doc['result']['timing_gate'] and pp<=5.,imported=imports(doc))
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['run'],['check'])
    doc=read(OUT)
    assert verify(doc)==doc['result']
    if sys.argv[1]=='run':
        a=analyze(doc)
        a['result']=summarize(doc,a)
        rp.write(REPORT,a)
    a=read(REPORT)
    assert a['result']==summarize(doc,a)
    print(a['result'])
