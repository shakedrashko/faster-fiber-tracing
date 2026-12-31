"""Download only fixed blocks for the 12 frozen regions. Missing requests stay visible."""
from choose import *
def base(sites):
    ask=set()
    for item in sites:
        c=item['center_xyz']
        assert len(c)==3 and all(a%512==0 for a in c)
        for prefix,side in [('original/sd2/2/0/',256),('ct.zarr/2/',512)]:
            for q in itertools.product(*(range((x-512)//side,(x+512)//side) for x in c[::-1])):
                ask.add(prefix+'/'.join(map(str,q)))
    assert len(ask)==144
    return ask
def regions():
    pin=read(D/'selection.json')
    for k,v in pin['pins'].items():assert sha((D/k).read_bytes())==v
    s=published()
    for name,scan in s.items():
        selected={('low','middle')[q['slot']]:dict(center_xyz=q['site']['center_xyz']) for q in pin['regions'] if q['scan']==name}
        assert len(selected)==2 and selected['middle']['center_xyz'][2]>selected['low']['center_xyz'][2]
        folder=CACHE/name
        for k,item in scan['metadata'].items():assert describe((folder/k).read_bytes())==item
        assert read(folder/'original/sd2/2/.zarray')['compressor']==dict(channel_axis='first',id='vc-delta3d',quant=1)
        for key in ('cases.json','ct-files.json'):save(folder/key,dict(sites=selected))
        yield name,scan,selected
def get_input(scan,k):
    src,part=k.split('/',1)
    dest=CACHE/scan['name']/k
    url=scan['sources'][src]+part
    b=fetch(url,dest,2**21,True)
    if b is None:return dict(status=404)
    if src=='ct.zarr':assert len(b)==2**21
    return dict(status=200,**describe(b))
def assemble():
    extra=read(D/'extra.json') if (D/'extra.json').exists() else {}
    listing={}
    for name,scan,selected in regions():
        keys=base(selected.values())
        for key in extra.get(name,[]):
            assert re.fullmatch(r'(?:original/sd2/2/0|ct[.]zarr/2)/[0-9]+/[0-9]+/[0-9]+',key)
            index=list(map(int,key.split('/')[-3:]))
            side=512 if key.startswith('ct.zarr') else 256
            assert min(max(abs(j*side+side/2-i) for i,j in zip(s['center_xyz'][::-1],index)) for s in selected.values())<1250
            keys.add(key)
        order=sorted(keys)
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            info=dict(zip(order,pool.map(lambda key:get_input(scan,key),order)))
        meta={k:dict(status=200,**r) for k,r in scan['metadata'].items()}
        assert not set(meta).intersection(info)
        files={**meta,**info}
        sources=scan['sources']
        listing[name]=dict(sites=selected,files=files,sources=sources)
        print(name,'files',len(files),'bytes',sum(r.get('bytes',0) for r in files.values()),
              'missing',sum(r['status']!=200 for r in files.values()),flush=True)
    stamp={p.name:sha(p.read_bytes()) for p in (P(__file__),D/'selection.json',D/'published.json')}
    if extra:stamp['extra.json']=sha((D/'extra.json').read_bytes())
    save(D/('inputs-extended.json' if extra else 'inputs.json'),dict(stamp=stamp,scrolls=listing))
if __name__=='__main__':assemble()
