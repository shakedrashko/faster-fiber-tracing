"""Check whether one-to-one fiber crossings persist across adjacent seed tiles."""
from geometry import *
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
def crossings(paths):
    locs=[[] for _ in range(3)]
    for path in paths:
        path=path[np.r_[True,np.linalg.norm(np.diff(path,axis=0),axis=1)>0]]
        dist=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        if dist[-1]<128.:continue
        for ax,plane in enumerate(MID):
            x=path[:,ax]
            for i in np.flatnonzero((x[1:]>=plane)!=(x[:-1]>=plane)):
                t=(plane-x[i])/(x[i+1]-x[i])
                s=dist[i]+t*(dist[i+1]-dist[i])
                if s<64 or s>dist[-1]-64:continue
                row=np.array([np.interp(s+np.arange(-64,65,32),dist,u) for u in path.T]).T
                assert abs(row[2,ax]-plane)<1e-6
                if np.all((row[2]>=BOX[0]) & (row[2]<BOX[1])):locs[ax].append(row)
    return [np.asarray(p,dtype='d').reshape(-1,5,3) for p in locs]
def match(a,b):
    d=np.minimum.reduce([np.maximum.reduce([cdist(a[:,i],u[:,i]) for i in range(5)]) for u in (b,b[:,::-1])])
    result=[]
    for threshold in (4.,8.,16.):
        good=d<=threshold+1.e-8
        rows,cols=linear_sum_assignment(good.astype('i'),maximize=True)
        result.append(int(good[rows,cols].sum()))
    return dict(left=len(a),right=len(b),matches=result)
def pool(seq):
    v=list(seq)
    den=sum(a[k] for a in v for k in ('left','right'))
    matches=[sum(a['matches'][i] for a in v) for i in range(3)]
    return dict(events=den,matched_pairs=matches,unmatched=[1.-2.*m/den if den else None for m in matches])
def tests():
    c=np.array(MID,dtype='d')
    h=c+np.array([[-110,0,11],[0,0,11],[110,0,11]])
    a,b,z=crossings([h])
    assert len(a)==1 and not len(b) and not len(z) and match(b,a)['matches']==[0,0,0]
    s=crossings([h[::-1]+[0,8,0]])[0]
    assert match(a,s)['matches']==[0,1,1]
    q=crossings([h,h[::-1]])[0]
    assert match(q,a)['matches']==[1,1,1] and match(q,q)['matches']==[2,2,2]
    assert len(crossings([h[:2],h[1:]])[0])==0
    jag=h.copy();jag[0,2]+=23;jag[2,2]-=23
    assert match(a,crossings([jag])[0])['matches']==[0,0,1]
    assert match(a,crossings([h+[0,600,0]])[0])['left']==1 and not len(crossings([h+[0,600,0]])[0])
    assert np.isclose(pool([match(a,q)])['unmatched'][1],1/3)
    print('Face checks passed: ties at a boundary, duplicate, reversed, empty, clipped and split paths.')
def analyze(report,root,partial):
    v=check(report,partial,root)
    rows=read(report)['rows']
    assert v['profile']=='two'
    sites=[crossings(geometry.pieces(dict(r,read=dict(records=r['pieces'],vertices=r['points'])),root/r['part'])) for r in rows]
    counts=[list(map(len,a)) for a in sites]
    result={}
    for name,indices in groups(len(rows)):
        data={'%02d-%02d'%(i,j):[match(a,b) for a,b in zip(sites[i],sites[j])] for i,j in indices}
        total=pool(c for q in data.values() for c in q)
        result[name]=dict(pairs=data,**total)
        print(name,total['events'],*[round(a*100,3) for a in total['unmatched']],flush=True)
    return dict(inputs={f.name:sha(f) for f in [P(__file__),D/'CROSSINGS.md',D/'geometry.py',D/'measure.py',P(geometry.__file__)]},
         complete=v['complete'],source=v['observations'],thresholds=[4,8,16],counts=counts,result=result)
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--path',type=P);a.add_argument('--pages',type=P)
    a.add_argument('--partial',action='store_true')
    a.add_argument('--tests',action='store_true')
    opt=a.parse_args()
    tests()
    if opt.tests:return
    path=opt.path or default_file('two')
    answer=analyze(path,opt.pages or D/'pages'/path.stem,opt.partial)
    print('Crossings by axis',answer['counts'])
    rp.write(D/('crossings-partial.json' if opt.partial else 'crossings.json'),answer)
if __name__=='__main__':
    assert __debug__
    main()
