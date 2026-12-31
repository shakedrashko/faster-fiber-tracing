"""Read published S3 common prefixes only to locate independent multi-channel predictions."""
import requests,xml.etree.ElementTree as ET
from pathlib import Path as P
import json,hashlib,sys,concurrent.futures
S3='https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/'
D=P(__file__).resolve().parent
def keys(k):
    with requests.Session() as s:
        s.trust_env=False
        with s.get(S3,params={'list-type':2,'delimiter':'/','prefix':k,'max-keys':250},timeout=24,stream=True) as r:
            if r.status_code!=200:return dict(status=r.status_code)
            assert r.url.startswith(S3)
            b=r.raw.read(300001,decode_content=True);assert len(b)<300001
            root=ET.fromstring(b)
            names=[x.text for x in root.findall('./{*}CommonPrefixes/{*}Prefix')]
            objects=[x.text for x in root.findall('./{*}Contents/{*}Key')]
            assert all(n.startswith(k) for n in names+objects)
            return dict(status=200,folders=names,files=objects,more=root.findtext('{*}IsTruncated')=='true')
def catalogue():
    info=keys('')
    print('status',info['status'])
    available=[k for k in info.get('folders',[]) if k.startswith('PHerc') and k.count('/')==1 and len(k)<28]
    print('published',len(available),flush=True)
    assert 'PHercParis4/' in available and len(available)<140
    bases={}
    def single(s):return keys(s+'representations/predictions/')
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for s,res in zip(available,pool.map(single,available)):
            bases[s]=res
    seen={k:keys(k) for q in bases.values() for k in q.get('folders',[]) if 'fiber' in k.lower() or 'fibre' in k.lower()}
    for k,q in seen.items():print(k,len(q.get('folders',[])),flush=True)
    print('with predictions',sum(bool(a.get('folders')) for a in bases.values()),flush=True)
    assert any(k.startswith('PHercParis4/') for k in seen)
    out=dict(endpoint=S3,base=info,predictions=bases,fibers=seen)
    (D/'catalogue.json').write_text(json.dumps(out,indent=1,sort_keys=True),encoding='utf8')
if __name__=='__main__':catalogue()
