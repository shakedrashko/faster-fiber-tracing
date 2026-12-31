"""Find exact published fields from the same fiber model as the example."""
from catalogue import S3,D
from pathlib import Path as P
import json,hashlib,threading,requests,concurrent.futures,re,sys,time
from urllib.parse import urlparse
def read(p):return json.loads(p.read_bytes())
def save(p,value):
    raw=(json.dumps(value,indent=1,sort_keys=True,allow_nan=False)+'\n').encode()
    if p.is_file():assert p.read_bytes()==raw
    else:
        q=p.with_suffix(p.suffix+'.part')
        q.write_bytes(raw);q.replace(p)
def sha(b):return hashlib.sha256(b).hexdigest()
def describe(b):return dict(bytes=len(b),sha256=sha(b))
local=threading.local()
CACHE=D/'scratch'
def fetch(k,f,limit=240000,optional=False):
    assert f.resolve()==f and f.is_relative_to(CACHE)
    assert '..' not in k and re.fullmatch('[A-Za-z0-9_./-]+',k) and k.startswith('PHerc')
    if f.exists():
        b=f.read_bytes()
        assert 0<len(b)<=limit
        return b
    if not hasattr(local,'http'):
        local.http=requests.Session()
        local.http.trust_env=False
    for j in range(4):
        try:
            with local.http.get(S3+k,allow_redirects=False,timeout=(10,50),stream=True) as r:
                if optional and r.status_code==404 and b'NoSuchKey' in r.raw.read(1400):return None
                if r.status_code!=200:raise OSError((k,r.status_code))
                b=r.raw.read(limit+1,decode_content=True)
                assert 0<len(b)<=limit
                if r.headers.get('Content-Length'):assert int(r.headers['Content-Length'])==len(b)
                f.parent.mkdir(exist_ok=True,parents=True)
                t=f.with_suffix(f.suffix+'.part')
                t.write_bytes(b);t.replace(f)
                return b
        except (requests.RequestException,OSError) as e:
            if j==3:raise
            time.sleep(2**j)
def sources():
    z=read(D/'catalogue.json')
    assert z['endpoint']==S3 and not z['base']['more']
    paths=sorted(x for info in z['fibers'].values() for x in info['folders'] if x.endswith('-fibers-20261018133330-L1/'))
    assert len(paths)==7
    return paths
def one(folder):
    s=folder.split('/')[0]
    work=CACHE/s
    b=fetch(folder+'inference.json',work/'inference.json',2**21)
    m=json.loads(b)
    assert m['status']=='completed' and m['source']['sample_id']==s,(s,m['source']['sample_id'],m['status'])
    name=m['manifest']
    pred=folder+name+'/'
    vol=m['source']['selected_origin']['path']
    assert pred.startswith(s+'/representations/predictions/fibers/') and pred.endswith('.zarr/')
    assert vol.startswith(s+'/volumes/'+m['source']['volume_id']+'-') and vol.endswith('.zarr/')
    paths={'original':pred,'ct.zarr':vol}
    meta={}
    for a,keys in [('original',['.zattrs','sd2/2/.zarray']),('ct.zarr',['.zgroup','.zattrs',*[str(i)+'/.zarray' for i in range(6)]])]:
        for k in keys:
            f=work/a/k
            raw=fetch(paths[a]+k,f,optional=True)
            if raw is not None:meta[a+'/'+k]=describe(raw)
    z=read(work/'original/.zattrs')['lasagna']
    p=read(work/'original/sd2/2/.zarray')
    c=read(work/'ct.zarr/2/.zarray')
    n=read(work/'ct.zarr/0/.zarray')
    check=dict(grid=z['base_shape_zyx']==n['shape']==m['source_scale']['base_shape_zyx'] and c['shape']==p['shape'][1:],
        channel=z['groups']['sd2']['channels']==['presence','nx','ny','width','sheet_nx','sheet_ny'] and z['groups']['sd2']['zarr']=='sd2/2',
        chunks=p['chunks']==[6,64,64,64] and c['chunks']==[128,128,128],
        format=c['dtype']==p['dtype']=='|u1' and c['compressor']==None and p['compressor']['id']=='vc-delta3d',
        allfiles=len(meta)==10,
        sample=p['dimension_separator']==c['dimension_separator']=='/' and m['source_scale']['source_to_base_factor']==2)
    print(s,vol.split('/')[-2],n['shape'],[k for k,v in check.items() if not v],len(meta),flush=True)
    return dict(name=s,inference=folder+'inference.json',inference_file=describe(b),sources=paths,metadata=meta,shape=n['shape'],tests=check)
def main():
    data={}
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for x in pool.map(one,sources()):data[x['name']]=x
    save(D/'published.json',dict(base=S3,model='20261018133330',scrolls=data))
if __name__=='__main__':main()
