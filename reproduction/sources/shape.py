"""Read every paired page and estimate the physical differences in the two public shortcuts.
A matched path in this analysis is a geometric agreement, not ground truth.
"""
import os,sys,json,hashlib,math
from pathlib import Path as P
for k in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
from audit import selected,summarize,read,D,rp,require,sha,METHODS
import numpy as np
from scipy.spatial import cKDTree
from numcodecs import Zstd
try:import msgpack
except ImportError:from pip._vendor import msgpack
def page_data(file,r):
    raw=file.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==r['pages'][file.name],'page digest')
    page=msgpack.unpackb(Zstd().decode(raw),raw=False)
    require(page['version']==2 and page['attribute_schema_version']==1 and page['coordinate_units']=='base_voxels','schema')
    result=[]
    for p in page['pieces']:
        a=np.array(p['points_base'],dtype='d')
        require(a.ndim==2 and a.shape[1]==3 and np.isfinite(a).all() and a.min()>0. and len(a)>=48,'points')
        result.append(a)
    return result
def pieces(r,root):
    out=[]
    for k in sorted(r['pages']):out.extend(page_data(root/k,r))
    require(len(out)==r['read']['records'] and sum(map(len,out))==r['read']['vertices'],'decode totals')
    return out
def segments(paths):
    if not paths:return np.empty((0,3)),np.empty((0,3)),np.empty(0)
    a=np.concatenate([q[:-1] for q in paths],axis=0)
    b=np.concatenate([q[1:] for q in paths],axis=0)
    lengths=np.linalg.norm(b-a,axis=1)
    ok=lengths>1.e-9
    return a[ok],((b-a)[ok]/lengths[ok,None]),lengths[ok]
def sample(z,step):
    a,d,length=z
    n=np.maximum(1,np.ceil(length/step).astype('i'))
    k=np.repeat(np.arange(len(n),dtype='i'),n)
    s=np.r_[0,np.cumsum(n)]
    w=length/n
    p=a[k]+((np.arange(len(k))-s[k]+.5)*w[k])[:,None]*d[k]
    return p,d[k],w[k]
def distance(z,u,step=1.):
    a,d,l=u
    p,t,w=sample(z,step)
    out=np.full(len(p),np.inf)
    if len(a) and len(p):
        center=a+d*l[:,None]*.5
        # A query within 8 of any segment is within 8 + half its length of the midpoint.
        ref=cKDTree(center)
        for j in range(0,len(p),30000):
            pairs=cKDTree(p[j:j+30000]).sparse_distance_matrix(ref,8.000001+l.max()/2,output_type='coo_matrix')
            i,k=pairs.row+j,pairs.col
            keep=abs(np.einsum('ij,ij->i',t[i],d[k]))>=.80
            i,k=i[keep],k[keep]
            dp=p[i]-a[k]
            s=np.clip(np.einsum('ij,ij->i',dp,d[k]),0.,l[k])
            e=np.linalg.norm(dp-s[:,None]*d[k],axis=1)
            np.minimum.at(out,i,e)
    return [float(w.sum()),*[float(w[out>r+1.e-8].sum()) for r in [1.,4.,8.]]]
def total(pairs):
    v=np.asarray(pairs,'d').sum(0)
    return dict(length_base=float(v[0]),gap_by_threshold=[float(a) for a in v[1:]],
                fraction=[float(a/v[0]) if v[0] else None for a in v[1:]])
def collect(d,folder,native=False):
    whole={}
    for r in d['rows']:
        if r['cycle']!=0:continue
        site,method=r['site'],r['method']
        root=folder/r['part']
        rows=whole.setdefault(site,{})
        require(method not in rows,'duplicate')
        rows[method]=pieces(r,root/'tiles' if native else root)
    return whole
def assess(points,step):
    rows={}
    for name,cases in points.items():
        base=cases['base']
        z=segments(base)
        rows[name]={}
        for m,q in cases.items():
            u=segments(q)
            equal=len(q)==len(base) and all(np.array_equal(x,y) for x,y in zip(q,base))
            if m in ('bounded','deferred'):require(equal,'loss of coordinates')
            same=[float(z[2].sum()),0.,0.,0.]
            a,b=(same,same) if equal else (distance(z,u,step),distance(u,z,step))
            rows[name][m]=dict(exact_sequence=equal,records=len(q),vertices=sum(map(len,q)),
                               ref_to_output=a,output_to_ref=b)
    totals={}
    for m in next(iter(rows.values())):
        totals[m]=dict(exact_sequences=sum(q[m]['exact_sequence'] for q in rows.values()),
          **{k:total([q[m][k] for q in rows.values()]) for k in ('ref_to_output','output_to_ref')})
    return dict(sites=rows,totals=totals,step=step,cosine=.8,thresholds=[1,4,8])
def tests():
    a=np.array([[0.,0.,0.],[8.,0.,0.],[16.,0.,0.]])
    z=segments([a])
    for step in [1.,.5]:
        def compare(paths):return distance(z,segments(paths),step)
        assert compare([a[::-1]])==[16.,0.,0.,0.]
        assert compare([a+[0,4,0]])==[16.,16.,0.,0.]
        assert compare([a+[0,9,0]])==[16.,16.,16.,16.]
        assert compare([])==[16.,16.,16.,16.]
        assert compare([np.array([[7.,-4.,0.],[7.,4.,0.]])])==[16.,16.,16.,16.]
        assert compare([a[:2]])==[16.,7.,4.,0.]
        assert distance(segments([]),z,step)==[0.]*4
        assert compare([a[:2],a[1:]])==[16.,0.,0.,0.]
    y=total([[16.,7.,4.,0.],[4.,0.,1.,0.]])
    assert np.allclose(y['fraction'],[.35,.25,0])
    print('Segment projections, reverse orientation, empty paths, crossing and cut passed.')
def run():
    f=selected()
    d=read(f)
    summary=summarize(d)
    path=D/'pages'/f.name.split('-measure')[0]
    p=collect(d,path)
    require(len(p)==len(summary['sites']) and all(set(v)==set(METHODS) for v in p.values()),'cohort')
    obj=dict(measure=sha(f),algorithm=sha(P(__file__)),analysis=assess(p,1.),sensitivity=assess(p,.5))
    rp.write(D/'geometry.json',obj)
    for m,z in obj['analysis']['totals'].items():
        print(m,z['exact_sequences'],z['ref_to_output']['fraction'],z['output_to_ref']['fraction'])
if __name__=='__main__':
    require(__debug__,'assertions')
    tests()
    if '--run' in sys.argv:run()
