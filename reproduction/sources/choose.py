"""Pick sites from low resolution CT alone, before fetching fiber values."""
from manifests import *
import numpy as np,math,itertools
def published():
    d=read(D/'published.json')
    assert d['base']==S3 and d['model']=='20261018133330'
    scans={k:v for k,v in d['scrolls'].items() if k!='PHercParis4'}
    assert len(scans)==6 and all(all(x['tests'].values()) for x in scans.values())
    return scans
def sites(scan,n,spin):
    z,y,x=scan['shape']
    cx,cy=x/1024.,y/1024.
    radius=min(x,y)/512.
    ct=round((.28,.54)[n]*z/512)
    offset=int(sha(scan['name'].encode())[:8],16)*2*math.pi/2**32+n*math.pi+spin*math.pi/2.
    for xx in range(3,x//512-2):
        for yy in range(3,y//512-2):
            dx,dy=xx-cx,yy-cy
            if not .09*radius<=math.hypot(dx,dy)<=.34*radius:continue
            if math.cos(math.atan2(dy,dx)-offset)<math.cos(.45):continue
            yield (xx*512,yy*512,ct*512)
def need(c):
    return list(itertools.product(*(range((v//32-6)//128,(v//32+6)//128+1) for v in c[::-1])))
def key(q):return '5/'+'/'.join(map(str,q))
def slice_at(c,data):
    a=np.zeros((13,)*3,'u1')
    start=np.array(c[::-1])//32-6
    covered=0
    for q in need(c):
        rel=np.array(q)*128-start
        out=tuple(slice(max(v,0),min(v+128,13)) for v in rel)
        src=tuple(slice(max(-v,0),min(128,13-v)) for v in rel)
        a[out]=data[q][src]
        covered+=a[out].size
    assert covered==a.size
    return a
def measure(scan,slot,spin=0):
    s=scan['name']; work=CACHE/s
    level=read(work/'ct.zarr/5/.zarray')
    assert level['chunks']==[128]*3 and level['compressor'] is None and level['fill_value']==0
    assert level['dimension_separator']=='/' and level['dtype']=='|u1'
    candidates=list(sites(scan,slot,spin))
    required=sorted(set(q for c in candidates for q in need(c)))
    assert candidates and 0<len(required)<=36
    checks={};data={}
    for q in required:
        k=key(q)
        b=fetch(scan['sources']['ct.zarr']+k,work/'survey'/k,2**21,True)
        if b is None:b=bytes(2**21);state=404
        else:state=200
        data[q]=np.frombuffer(b,dtype=np.uint8).reshape(128,128,128)
        checks[k]=dict(status=state,**describe(b))
    stats=[]
    for c in candidates:
        a=slice_at(c,data)
        lo,hi=np.percentile(a,[10.,90.])
        pct=float((a>0).mean())
        variation=float(np.std(np.clip(a,lo,hi)))
        stats.append(dict(center_xyz=list(c),score=variation*pct,occupied=pct,low=float(lo),high=float(hi)))
    stats.sort(key=lambda r:(r['score'],r['center_xyz']))
    pick=stats[int(.75*len(stats))]
    if pick['score']==0:
        active=[a for a in stats if a['score']>0]
        if len(active)>=8:pick=active[int(.75*len(active))]
        elif spin<3:
            more=measure(scan,slot,spin+1)
            more['earlier'].append(dict(quarter_turns=spin,candidates=stats,ct=checks))
            return more
        else:raise ValueError((s,slot,'no eligible sector'))
    print(s,slot,len(candidates),len(data),pick['center_xyz'],round(pick['score'],2),round(pick['occupied'],3),flush=True)
    return dict(scan=s,slot=slot,quarter_turns=spin,earlier=[],all=stats,site=pick,ct=checks)
def choose():
    pairs=[(p,i) for p in published().values() for i in range(2)]
    def survey(scan):return [measure(scan,i) for i in range(2)]
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        records=[r for group in pool.map(survey,published().values()) for r in group]
    assert len(records)==len(pairs)==12
    meta={p.name:sha(p.read_bytes()) for p in (D/'TRANSFER.md',D/'published.json',D/'manifests.py',P(__file__))}
    save(D/'selection.json',dict(pins=meta,regions=records))
if __name__=='__main__':choose()
