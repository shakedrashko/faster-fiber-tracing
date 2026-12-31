"""Build the offline path viewer from SHA-checked native outputs. No network or build required."""
import os, json, hashlib, base64, argparse
from pathlib import Path
for k in ('MKL_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np
from scipy.spatial import cKDTree
from numcodecs import Zstd
try:import msgpack
except ImportError:from pip._vendor import msgpack
HERE=Path(__file__).resolve().parent
def read(path):
    return json.loads(path.read_bytes())
def encode(q):
    return base64.b64encode(q.tobytes(order='C')).decode('ascii')
def decoded(path,r):
    pages=r['pages']
    assert {v.name for v in path.glob('*.msgpack.zst')}==set(pages)
    a=[];b=[]
    for k,h in sorted(pages.items()):
        data=(path/k).read_bytes()
        assert hashlib.sha256(data).hexdigest()==h
        page=msgpack.unpackb(Zstd().decode(data),raw=False)
        assert (page['version'],page['coordinate_units'],page['attribute_schema_version'])==(2,'base_voxels',1)
        for p in page['pieces']:
            pts=np.array(p['points_base'],dtype=np.float64)
            assert pts.ndim==2 and pts.shape[1]==3 and np.isfinite(pts).all() and len(pts)>=48
            a.append(pts[:-1]);b.append(pts[1:])
    assert len(a)==r['summary']['pieces']
    assert sum(len(s)+1 for s in a)==(r['points'] if 'points' in r else r['read']['vertices'])
    if not a:return np.zeros((0,2,3))
    result=np.stack([np.concatenate(a),np.concatenate(b)],axis=1)
    return result[np.linalg.norm(result[:,1]-result[:,0],axis=1)>1.e-9]
def clip(segments,center,edge):
    # Clip actual line segments in 3D. The opposite side is left whole for matching.
    p=segments[:,0]-center; v=segments[:,1]-segments[:,0];r=edge/2
    lo=np.zeros(len(p));hi=np.ones(len(p));ok=np.ones(len(p),dtype=bool)
    for j in range(3):
        a=p[:,j];d=v[:,j];nz=d!=0
        ok&=nz|(np.abs(a)<=r)
        x=(-r-a[nz])/d[nz];y=(r-a[nz])/d[nz]
        lo[nz]=np.maximum(lo[nz],np.minimum(x,y))
        hi[nz]=np.minimum(hi[nz],np.maximum(x,y))
    keep=ok&(hi>lo)
    q=np.stack([p[keep]+v[keep]*t[keep,None] for t in (lo,hi)],axis=1)
    assert (np.abs(q)<r+1.e-6).all()
    return q+center
def classify(q,other,edge):
    # Each displayed segment with one or more unmatched samples is flagged.
    a=q[:,0];v=q[:,1]-a
    lengths=np.linalg.norm(v,axis=1)
    assert (lengths>0).all()
    count=np.maximum(1,np.ceil(lengths).astype(int))
    seq=np.repeat(np.arange(len(count)),count)
    p=a[seq]+v[seq]*((np.arange(len(seq))-(np.cumsum(count)-count)[seq]+.5)/count[seq])[:,None]
    w=lengths[seq]/count[seq]
    u=v/lengths[:,None]
    matches=np.zeros(len(p),dtype=bool)
    if len(other) and len(seq):
        start=other[:,0]
        delta=other[:,1]-start
        dist=np.linalg.norm(delta,axis=1)
        d=delta/dist[:,None]
        ref=cKDTree(start+.5*delta)
        for offset in range(0,len(p),20000):
            m=cKDTree(p[offset:offset+20000]).sparse_distance_matrix(
                ref,4.000001+dist.max()/2,output_type='coo_matrix')
            i,k=m.row+offset,m.col
            close=np.abs(np.einsum('ij,ij->i',u[seq[i]],d[k]))>=.8
            i=i[close];k=k[close]
            t=p[i]-start[k]
            s=np.clip(np.einsum('ij,ij->i',t,d[k]),0.,dist[k])
            matches[i[np.linalg.norm(t-s[:,None]*d[k],axis=1)<=4.00000001]]=True
    gaps=np.zeros(len(q),dtype=np.uint8)
    gaps[seq[~matches]]=1
    assert abs(w.sum()-lengths.sum())<1.e-6
    return dict(mark=encode(np.packbits(gaps,bitorder='little')),marked=int(gaps.sum()),
                length=round(float(w.sum()),6),unmatched=round(float(w[~matches].sum()),6))
def scene(id_,label,center,edge,items,large):
    data={};view={}
    for tag,(r,t,points) in items.items():
        subset=clip(points,center,edge);view[tag]=subset
        normalized=(subset-center)/edge+.5
        coords=np.rint(np.clip(normalized,0.,1.)*4095).astype('<u2')
        assert (abs(coords.astype(float)/4095-normalized)<=.5001/4095).all()
        data[tag]=dict(time=t,paths=r['summary']['pieces'],count=len(subset),xyz=encode(coords))
    pairs={}
    for a,b in [('u','d'),('l','p'),('u','l')]+([('u','r')] if large else []):
        x=items[a];y=items[b]
        ident=x[0]['pages']==y[0]['pages']
        if not large and b in ('d','p'):assert ident
        if ident:
            assert data[a]['xyz']==data[b]['xyz']
            size=len(view[a])
            length=round(float(np.linalg.norm(view[a][:,1]-view[a][:,0],axis=1).sum()),6)
            left=right=dict(mark=encode(np.zeros((size+7)//8,dtype='u1')),marked=0,length=length,unmatched=0)
        else:
            left=classify(view[a],y[2],edge);right=classify(view[b],x[2],edge)
        pairs[a+b]=dict(left=left,right=right,identical=ident,same=sum(x[0]['pages'][k]==h for k,h in y[0]['pages'].items()),
                        pages=len(y[0]['pages']))
    print(id_,[v['count'] for v in data.values()],
          [round(100*(p['left']['unmatched']+p['right']['unmatched'])/max(1,p['left']['length']+p['right']['length']),3)
           for p in pairs.values()],flush=True)
    return dict(id=id_,name=label,edge=edge,large=large,runs=data,pairs=pairs)
def region(repro,pages):
    runs={}
    for mode,a,b in [('base','u','d'),('limited','l','p')]:
        doc=read(repro/'region'/(mode+'.json'))
        assert doc['complete'] and len(doc['rows'])==4
        for i,r in enumerate(doc['rows'][:3 if mode=='base' else 2]):
            k=b if i==0 else a if i==1 else 'r'
            assert r['method']==('candidate' if i==0 else 'reference')
            points=decoded(pages/mode/r['part'],r)
            bounds=r['effective']['stream']['box_base_xyz']
            center=np.array(bounds,dtype='d').mean(axis=0)
            assert (np.diff(bounds,axis=0)==2048).all()
            runs[k]=(r,r['elapsed'],points)
    return scene('paris','PHercParis4',center,1024,runs,True)
def transfer(repro,pages):
    sources=[('full','upstream','patched','u','d'),('results','limited','extended','l','p')]
    trials={q:read(repro/'capped'/(q+'.json'))['rows'] for q,*_ in sources}
    for site in sorted({r['site'] for r in trials['full']}):
        runs={}
        for q,old,new,a,b in sources:
            for version,key in [(old,a),(new,b)]:
                [r]=[x for x in trials[q] if x['version']==version and x['site']==site and x['cycle']==0]
                points=decoded(pages/q/r['part'],r)
                bounds=r['read']['config']['box_base_xyz']
                assert (np.diff(bounds,axis=0)==768).all()
                center=np.array(bounds,dtype='d').mean(axis=0)
                runs[key]=(r,r['summary']['wall_seconds'],points)
        yield scene(site,' / '.join(site.split('-')),center,768,runs,False)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--records',type=Path,required=True)
    ap.add_argument('--region-pages',type=Path,required=True)
    ap.add_argument('--transfer-pages',type=Path,required=True)
    ap.add_argument('--output',required=True,type=Path)
    args=ap.parse_args()
    scenes=[region(args.records,args.region_pages),*transfer(args.records,args.transfer_pages)]
    assert len(scenes)==13
    text=json.dumps(scenes,separators=(',',':'),allow_nan=False)
    assert '<' not in text
    args.output.write_text(text+'\n',encoding='ascii',newline='\n')
    print('Scene bytes',len(text))
if __name__=='__main__':
    assert __debug__
    main()
