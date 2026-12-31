"""Add two local continuations of the observed outermost SD2 requests."""
from inventory_dense import *
import inventory_dense as prev
TRACK=D/'tail.json'
def signed():
    return prev.signed()|{p.name:sha(p) for p in [P(__file__),D/'TAIL.md',prev.TRACK]}
def volume():
    urls,expected=prev.volume()
    prior=read(prev.TRACK)
    assert prior['pins']==prev.signed() and set(prior['objects'])==set(urls)
    h='original/sd2/2/0/'
    lead=read(rp.HERE/'cases.json')['url']+'/'
    assert lead.startswith(S3)
    for zyx in [(range(73,80),range(55,59),range(76,82)),(range(81,86),range(58,63),range(87,89))]:
        for z,y,x in itertools.product(*zyx):
            k=h+f'{z}/{y}/{x}'
            assert urls.setdefault(k,lead+k.split('/',1)[1])==lead+k.split('/',1)[1]
    assert len(urls)==1292
    return urls,expected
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
