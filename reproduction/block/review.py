"""Recalculate the declared gates from persistent eight-tile records with Python's standard library."""
from measure import *
import itertools
def merge(pairs,mode):
    values=[v[k] for v in pairs.values() for k in (['forward','backward'] if mode=='both' else [mode])]
    assert all(0<=v[3]<=v[2]+1e-8 and v[2]<=v[1]+1e-8 and v[1]<=v[0]+1e-8 for v in values)
    a,b,c,d=map(sum,zip(*values))
    assert a>0
    return dict(length_base=a,gap_by_threshold=[b,c,d],fraction=[z/a for z in (b,c,d)])
def same(a,b):return math.isclose(a,b,rel_tol=1.e-10,abs_tol=1.e-10)
def cohort(n):
    rows=(METHODS+METHODS[::-1])[:n]
    indices={m:[i for i,v in enumerate(rows) if v==m] for m in METHODS}
    expected={'repeat_'+m:list(itertools.combinations(z,2)) for m,z in indices.items()}
    expected.update({'cross_'+m:list(itertools.product(indices['base'],z)) for m,z in indices.items() if m!='base'})
    return {name:{'%02d-%02d'%p for p in pairs} for name,pairs in expected.items() if pairs}
def assess(raw,geom,partial=False):
    s=check(raw,partial)
    r=read(geom)
    assert s['observations']==r['source'] and r['complete']==s['complete'] and len(s['jobs'])==r['jobs']
    assert r['analysis']==sha(D/'geometry.py') and r['measure']==sha(D/'measure.py') and r['geometry']==sha(D.parent/'sources/shape.py')
    assert r['cosine']==.8 and r['thresholds']==[1.,4.,8.]
    group=cohort(r['jobs'])
    assert set(r['scores'])==set(group)
    norms={}
    for name,sub in r['scores'].items():
        q=sub['runs']
        assert set(q)=={'1.0','0.5'}
        for run in q.values():
            z=run['pairs']
            assert set(z)==group[name]
            for key,pair in z.items():
                i,j=map(int,key.split('-'))
                assert same(pair['forward'][0]*.0024,s['jobs'][i]['mm'])
                assert same(pair['backward'][0]*.0024,s['jobs'][j]['mm'])
            for side in ('forward','backward'):
                exp=merge(z,side)
                assert same(run[side]['length_base'],exp['length_base'])
                for field in ('gap_by_threshold','fraction'):
                    y=run[side][field]
                    assert len(y)==3 and all(same(a,b) for a,b in zip(y,exp[field]))
            assert len(run['symmetric'])==3
            assert all(same(a,b) for a,b in zip(run['symmetric'],merge(z,'both')['fraction']))
        drift=max(abs(a-b) for a,b in zip(q['1.0']['symmetric'],q['0.5']['symmetric']))
        assert same(drift,sub['sensitivity'])
        norms[name]=dict(percent_gaps=[100*x for x in q['1.0']['symmetric']],max_change_pp=100*drift)
    s.update(gaps=norms)
    if s['complete']:
        assert len(s['jobs'])==8
        base=[u['command'] for u in s['by_order']['base']]
        gap=(norms['cross_bounded']['percent_gaps'][1]-norms['repeat_base']['percent_gaps'][1])
        s.update(delta_pp=gap,pass_plan=all(g>1 for g in base) and s['ratios']['uncapped']['command']>2 and gap<=5.)
    return s
def continuity(p):
    report=read(D/'crossings.json')
    entries=(D/'crossings.py',D/'CROSSINGS.md',D/'geometry.py',D/'measure.py',D.parent/'sources/shape.py')
    assert report['inputs']=={q.name:sha(q) for q in entries}
    assert report['source']==sha(p) and report['complete'] and report['thresholds']==[4,8,16]
    counts=report['counts']
    plan=cohort(8)
    assert len(counts)==8 and all(len(q)==3 for q in counts) and set(plan)==set(report['result'])
    stats={}
    for name,indices in plan.items():
        info=report['result'][name]
        assert set(info['pairs'])==indices
        events=0;hits=[0]*3
        for pair,axis in info['pairs'].items():
            i,j=map(int,pair.split('-'))
            assert len(axis)==3
            for ax,e in enumerate(axis):
                n,m=counts[i][ax],counts[j][ax]
                assert n==e['left'] and m==e['right'] and n>=0 and m>=0
                a,b,c=e['matches']
                assert 0<=a<=b<=c<=min(n,m)
                hits=[a+b for a,b in zip(hits,e['matches'])]
                events+=n+m
        assert events==info['events'] and hits==info['matched_pairs']
        assert info['unmatched']==[1-2*k/events if events else None for k in hits]
        stats[name]=dict(events=events,hits=hits,unmatched=info['unmatched'])
    return stats
def run():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--path',type=P)
    ap.add_argument('--geometry',type=P)
    ap.add_argument('--partial',action='store_true')
    ap.add_argument('--write',action='store_true')
    args=ap.parse_args()
    p=args.path or default_file('two')
    g=args.geometry or D/'geometry.json'
    a=assess(p,g,args.partial)
    if not args.partial:
        a.update(continuity=continuity(p))
        a.update(imported=imported(p,D/'readback'/('import-'+p.name)))
        out=D/'results.json'
        if args.write:rp.write(out,a)
        assert read(out)==a
    for k,r in a['ratios'].items():
        print('Time vs bounded',k,'command, tracer, cpu, cpu per mm',*[round(r[z],4) for z in ('command','tracing','cpu','per_mm_cpu')])
    print('Gap at 4 voxels %', {k:round(v['percent_gaps'][1],4) for k,v in a['gaps'].items()})
    if a['complete']:print('Plan',a['pass_plan'],'import',a['imported'])
if __name__=='__main__':
    assert __debug__
    run()
