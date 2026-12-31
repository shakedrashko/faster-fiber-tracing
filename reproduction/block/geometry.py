"""Compare paths on the connected fixture across ordinary two-worker launches."""
from measure import *
import itertools
sys.path.insert(0,str(D.parent/'sources'))
import shape as geometry
import numpy as np
def parts(row,folder):
    paths=geometry.pieces(dict(row,read=dict(records=row['pieces'],vertices=row['points'])),folder/row['part'])
    seg=geometry.segments(paths)
    assert math.isclose(float(seg[-1].sum()),row['length'],rel_tol=1e-10)
    return seg
def direction(first,second,step):
    result=geometry.distance(first,second,step)
    assert all(a>=b-1e-7 for a,b in zip(result,result[1:])) and result[-1]>=0
    return result
def compare(first,second,step):
    return dict(forward=direction(first,second,step),backward=direction(second,first,step))
def groups(n):
    key=METHODS+METHODS[::-1]
    for i,m in enumerate(METHODS):
        if n>7-i:yield 'repeat_'+m,[(i,7-i)]
    for m in METHODS:
        if m=='base':continue
        pairs=list(itertools.product([i for i in range(n) if key[i]=='base'],[j for j in range(n) if key[j]==m]))
        if pairs:yield 'cross_'+m,pairs
def combined(rows):
    sides={k:geometry.total([q[k] for q in rows]) for k in ['forward','backward']}
    total=geometry.total([q[k] for q in rows for k in ('forward','backward')])
    return dict(**sides,symmetric=total['fraction'])
def calculate(report,folder,partial):
    v=check(report,partial,folder)
    doc=read(report)
    assert v['profile']=='two'
    geometry.tests()
    n=len(doc['rows'])
    assert n>=2
    data=[parts(row,folder) for row in doc['rows']]
    scores={}
    for group,pairs in groups(n):
        by_step={}
        for step in (1.,.5):
            values={'%02d-%02d'%(i,j):compare(data[i],data[j],step) for i,j in pairs}
            by_step[str(step)]=dict(pairs=values,**combined(list(values.values())))
        drift=max(abs(x-y) for x,y in zip(*(a['symmetric'] for a in by_step.values())))
        scores[group]=dict(runs=by_step,sensitivity=drift)
        print(group,len(pairs),*[round(t*100,4) for t in by_step['1.0']['symmetric']],
            'change, pp',round(100*drift,4),flush=True)
    return dict(source=v['observations'],complete=v['complete'],jobs=n,measure=sha(D/'measure.py'),
        geometry=sha(P(geometry.__file__)),analysis=sha(P(__file__)),thresholds=[1.,4.,8.],cosine=.8,scores=scores)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--path',type=P)
    ap.add_argument('--pages',type=P)
    ap.add_argument('--out',type=P)
    ap.add_argument('--partial',action='store_true')
    args=ap.parse_args()
    q=args.path or default_file('two')
    out=args.out or D/'geometry.json'
    if args.partial:assert args.path and args.out and out.resolve()!=(D/'geometry.json').resolve()
    v=calculate(q,args.pages or D/'pages'/q.stem,args.partial)
    rp.write(out,v)
if __name__=='__main__':
    assert __debug__
    main()
