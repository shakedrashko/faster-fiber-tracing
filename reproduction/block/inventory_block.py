"""Construct the complete dense support in two channels around one connected seed box."""
from pathlib import Path as P
import sys,hashlib,time,itertools,urllib.request,urllib.error,concurrent.futures as cf
D=P(__file__).resolve().parent
BASE=D.parent/'sheet-normal'
if not BASE.is_dir():BASE=D.parent/'sheetnormal'
sys.path.insert(0,str(BASE))
from verify import require,sha,read,rp,integrity
MID=(20992,16384,20480)
BOX=[[v+s for v in MID] for s in [-512,512]]
KEYS=[list(q) for q in itertools.product(*(range(v//512-1,v//512+1) for v in MID))]
TRACK=D/'support.json'
S3='https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHercParis4/'
def volume():
    require(sha(rp.HERE/'checks.json')=='8ec85fbb415d82602c813ef52fe512ca556fa90dcc4a1104a7b8b3ea1bb6f5f1','reader')
    integrity()
    expect={p.as_posix():(u,r) for p,u,r in rp.declare('long')}
    urls={k:v[0] for k,v in expect.items() if P(k).name.startswith('.')}
    for h,step in [('original/sd2/2/0/',256),('ct.zarr/2/',512)]:
        bins=[range((c-1024)//step,(c+1024)//step) for c in MID[::-1]]
        lead=next(url[:-len(k.split('/',1)[1])] for k,(url,r) in expect.items() if k.startswith(h) and url.endswith(k.split('/',1)[1]))
        for z,y,x in itertools.product(*bins):
            p=h+f'{z}/{y}/{x}'
            urls[p]=lead+p.split('/',1)[1]
            if p in expect:require(expect[p][0]==urls[p],'URL')
    require(len(urls)==586 and all(u.startswith(S3) for u in urls.values()),'object list')
    return urls,expect
def signed():
    return {p.name:sha(p) for p in (D/'PLAN.md',P(__file__),rp.HERE/'checks.json')}
class LocalOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def acquire():
    urls,expected=volume()
    cache=D.parent/'cache'
    own=D/'scratch'
    for d in sorted({(own/k).parent for k in urls if k not in expected}):
        require(d.resolve()==d,'input directory')
        d.mkdir(parents=True,exist_ok=True)
    def one(k):
        if k in expected:
            f=cache/k
            v=expected[k][1]
            require(f.is_file() and f.resolve()==f and f.stat().st_size==v['bytes'] and sha(f)==v['sha256'],k)
        else:
            f=own/k
            require(f.resolve()==f,'alias')
            if not f.exists():
                u=urls[k]
                for attempt in range(5):
                    try:
                        with urllib.request.build_opener(LocalOnly()).open(u,timeout=40) as r:
                            require(r.status==200 and r.geturl()==u,u)
                            body=r.read(2**21+1)
                            require(0<len(body)<=2**21 and len(body)==int(r.headers['Content-Length']),k)
                        break
                    except urllib.error.HTTPError as e:
                        if e.code==404:raise
                        if attempt==4:raise
                        time.sleep(1+2**attempt)
                    except OSError:
                        if attempt==4:raise
                        time.sleep(1+2**attempt)
                tmp=f.with_name(f.name+'.part')
                with tmp.open('xb') as w:w.write(body)
                tmp.rename(f)
            require(0<f.stat().st_size<=2**21,k)
            if k.startswith('ct.zarr/2/'):require(f.stat().st_size==2**21,k)
        return k,dict(bytes=f.stat().st_size,sha256=sha(f),known=k in expected)
    with cf.ThreadPoolExecutor(max_workers=4) as w:data=dict(w.map(one,sorted(urls)))
    manifest=dict(box=BOX,keys=KEYS,pins=signed(),objects=data)
    if TRACK.exists():require(manifest==read(TRACK),'input manifest changed')
    else:rp.write(TRACK,manifest)
    for old in (False,True):
        parts=[r['bytes'] for r in data.values() if r['known']==old]
        print('reuse',old,'files',len(parts),'bytes',sum(parts),flush=True)
if __name__=='__main__':
    assert __debug__
    if sys.argv[1:]==['--acquire']:acquire()
    else:
        u,e=volume()
        print('objects',len(u),'additional',len(u.keys()-e.keys()),'bounds',BOX,'keys',KEYS)
