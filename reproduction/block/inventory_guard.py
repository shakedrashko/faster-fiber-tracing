"""Supplement an observed outlying reverse path and pad all six sides."""
from inventory_tail import *
import inventory_tail as prev
TRACK=D/'guard.json'
def signed():
    return prev.signed()|{p.name:sha(p) for p in [P(__file__),D/'GUARD.md',prev.TRACK]}
def volume():
    urls,expected=prev.volume()
    prior=read(prev.TRACK)
    assert prior['pins']==prev.signed() and set(prior['objects'])==set(urls)
    lead=read(rp.HERE/'cases.json')['url']+'/'
    assert lead.startswith(S3)
    dense=tuple(range(c//256-6,c//256+6) for c in MID[::-1])
    for zyx in [dense,(range(71,74),range(63,69),range(82,88)),(range(75,81),range(55,58),range(77,83))]:
        for z,y,x in itertools.product(*zyx):
            k=f'original/sd2/2/0/{z}/{y}/{x}'
            assert urls.setdefault(k,lead+k.split('/',1)[1])==lead+k.split('/',1)[1]
    assert 2000<=len(urls)<2300
    return urls,expected
def acquire():
    urls,expected=volume()
    cache=D.parent/'cache'
    own=D/'scratch'
    for d in sorted({(own/k).parent for k in urls if k not in expected}):
        require(d.resolve()==d,'input directory')
        d.mkdir(parents=True,exist_ok=True)
    import requests,threading
    group=threading.local()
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
                        if not hasattr(group,'session'):
                            group.session=requests.Session()
                            group.session.trust_env=False
                        with group.session.get(u,timeout=(10,40),allow_redirects=False,stream=True) as r:
                            require(r.status_code==200 and r.url==u,'unavailable '+k+' '+str(r.status_code))
                            body=r.raw.read(2**21+1,decode_content=True)
                            require(0<len(body)<=2**21 and len(body)==int(r.headers['Content-Length']),k)
                        break
                    except (requests.RequestException,OSError,RuntimeError):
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
    baseline=read(prev.TRACK)['objects']
    assert all(data[k]==v for k,v in baseline.items())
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
