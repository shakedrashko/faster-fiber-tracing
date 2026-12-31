"""Prepare only the cache blocks for a bounded 4 x 4 x 4 group of native Paris 4 tiles."""
from pathlib import Path as P
import itertools,sys,hashlib,json,time,os,re
D=P(__file__).resolve().parent
BASE=D.parent
sys.path.insert(0,str(BASE/'block'))
import measure as m
from measure import rp,read,sha,S3,MID
BOX=[[v+s for v in MID] for s in [-1024,1024]]
KEYS=[list(v) for v in itertools.product(*(range(c//512-2,c//512+2) for c in MID))]
PRIOR=BASE/'block/guard.json'
INDEX=D/'index.json'
H='original/sd2/2/0/'
T='ct.zarr/2/'
def url(k):
    assert re.fullmatch(r'(?:original/sd2/2/0/|ct\.zarr/2/)\d+/\d+/\d+',k)
    a=read(rp.HERE/'cases.json')['url'] if k.startswith(H) else read(rp.HERE/'ct-files.json')['source']
    assert a.startswith(S3)
    return a.rstrip('/')+'/'+k.split('/',1)[1]
def keys():
    p=read(PRIOR)['objects']
    r=set(p)
    for h,s,t in ((T,512,3),(H,256,8)):
        b=[range(c//s-t,c//s+t) for c in MID[::-1]]
        r.update(h+'%d/%d/%d'%v for v in itertools.product(*b))
    return sorted(r)
def acquire():
    import requests,threading,concurrent.futures
    prev=m.manifest()
    dirs=D/'extra'
    names=keys()
    print('Prior',len(prev),'in full manifest of',len(names),flush=True)
    assert 4300<=len(names)<4600 and len(KEYS)==64
    for p in sorted({(dirs/k).parent for k in names if k not in prev}):
        assert p.resolve()==p and p.is_relative_to(dirs)
        p.mkdir(parents=True,exist_ok=True)
    sessions=threading.local()
    def one(k):
        if k in prev:return k,prev[k]
        if not hasattr(sessions,'s'):
            sessions.s=requests.Session()
            sessions.s.trust_env=False
        u=url(k);f=dirs/k
        assert f.resolve()==f
        if not f.exists():
            for j in range(6):
                try:
                    with sessions.s.get(u,stream=True,allow_redirects=False,timeout=38) as r:
                        if r.status_code!=200:raise RuntimeError((r.status_code,k))
                        data=r.raw.read(2**21+1,decode_content=True)
                        assert len(data)==int(r.headers['Content-Length']) and 0<len(data)<=2**21 and r.url==u
                        if k.startswith(T):assert len(data)==2**21
                    break
                except (requests.RequestException,RuntimeError,OSError):
                    if j>=5:raise
                    time.sleep(1+2**j)
            tmp=f.with_suffix('.part')
            with tmp.open('xb') as out:out.write(data)
            tmp.rename(f)
        assert f.stat().st_size<=2**21 and (not k.startswith(T) or f.stat().st_size==2**21)
        return k,dict(bytes=f.stat().st_size,sha256=sha(f),known=False)
    files={}
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        for k,v in ex.map(one,names):
            files[k]=v
            if len(files)%200==0:print(len(files),sum(r['bytes'] for k,r in files.items() if k not in prev),flush=True)
    index=dict(prior=sha(PRIOR),driver=sha(P(__file__)),box=BOX,keys=KEYS,objects=files)
    if INDEX.exists():assert read(INDEX)==index
    else:rp.write(INDEX,index)
def confirm():
    data=read(INDEX)
    assert data['prior']==sha(PRIOR) and data['driver']==sha(P(__file__)) and data['keys']==KEYS and data['box']==BOX
    old=m.manifest()
    rows=data['objects']
    assert sorted(rows)==keys() and all(rows[k]==v for k,v in old.items())
    assert all(m.hs(v['sha256']) and 0<v['bytes']<=2**21 for v in rows.values())
    return rows
if __name__=='__main__':
    assert __debug__
    if sys.argv[1:]==['acquire']:acquire()
    items=confirm()
    print(len(items),sum(v['bytes'] for v in items.values()),'verified')
