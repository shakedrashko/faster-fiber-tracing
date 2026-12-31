"""Compare normal schedules with other normal schedules on equal seed boxes.
All comparisons are geometric, not paper identity or recall of true fibers.
"""
from run import *
sys.path.insert(0,str(D.parent/'sources'))
import shape as geom
import itertools
def investigate(path):
    stats=audit(path)
    d=read(path)
    require(d['profile']=='short','short profile')
    points={}
    for r in d['rows']:
        key=r['site'],r['version'],r['cycle']
        files=D/'pages'/path.stem/r['part']
        require({p.name for p in files.glob('*.msgpack.zst')}==set(r['pages']),'missing pages')
        points[key]=geom.pieces(r,files)
    groups={}
    def add(group,key,a,b):
        row=groups.setdefault(group,{})
        row[key]=dict(base=points[a],other=points[b])
    for s in sorted(stats):
        for v0 in ('reference','candidate'):
            add('repeat_'+v0,s,(s,v0,0),(s,v0,1))
        for j,k in itertools.product((0,1),repeat=2):
            add('cross',s+str(j)+str(k),(s,'reference',j),(s,'candidate',k))
        add('probes',s,(s,'reference',-1),(s,'paired',-1))
    output={}
    for name,group in groups.items():
        primary,check=(geom.assess(group,t) for t in (1.,.5))
        def avg(r):
            x=r['totals']['other']
            return [float((a+b)/(x['ref_to_output']['length_base']+x['output_to_ref']['length_base']))
                   for a,b in zip(x['ref_to_output']['gap_by_threshold'],x['output_to_ref']['gap_by_threshold'])]
        summary=avg(primary)
        drift=max(abs(x-y) for x,y in zip(summary,avg(check)))
        print(name,'symmetric gap %',*[round(100*m,4) for m in summary],'max change in pp',round(100*drift,4))
        output[name]=dict(comparisons=primary,smaller_step=check,symmetric=summary,sensitivity=drift)
    ratios={}
    for q in ('cpu','wall'):
        ref,our=[sum(x[k][q] for x in stats.values()) for k in ('reference','candidate')]
        ratios[q]=dict(reference=ref,candidate=our,speed=ref/our)
        print(q,ref,our,round(ref/our,3))
    inputs=[path,D/'run.py',P(__file__),P(geom.__file__)]
    return dict(pins={p.name:sha(p) for p in inputs},timings=stats,ratios=ratios,geometry=output)
if __name__=='__main__':
    assert __debug__
    geom.tests()
    if 'test' in sys.argv:print('synthetic paths pass')
    else:
        f,=list((D/'reports').glob('short-*.json'))
        rp.write(D/'geometry.json',investigate(f))
