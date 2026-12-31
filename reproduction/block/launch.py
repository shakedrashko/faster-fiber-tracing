"""Check and time the original Python launcher on one dense, contiguous group of seed tiles."""
from inventory_guard import *
import os,math,subprocess,json
ENTRY=D.parent/'entrypoint'
sys.path.insert(0,str(ENTRY))
import compare_cli as cli
DATA=D/'input'
TMP='paris4-trace.template.txt'
def config(profile,method):
    workers=1 if profile in ('warm','one') else 2
    template=(rp.HERE/TMP).read_text()
    c=json.loads(template.replace('$'+'{TRACE_ACTIVE_FIBERS}',str(workers*10)).replace('$'+'{TRACE_WORKERS}',str(workers)))
    require(c['chunks']['core_base']==512 and c['stream']['seed_workers']==8 and len(c['trace'])==41,'recipe drift')
    require(c.pop('cache_bytes')=='auto','cache correction')
    c['prediction_manifest']=str(DATA/'original/.zattrs')
    c['source_identity']='fixture:'+sha(DATA/'original/.zattrs')
    c['keys_xyz']=KEYS
    c['stream'].update(box_base_xyz=BOX,ct_locator=str(DATA/'ct.zarr'))
    assert c['stream']['maximum_base']==64000 and c['stream']['ct_level']==2
    if profile=='warm':
        c['keys_xyz']=[[167,128,156]]
        c['chunks']['core_base']=128
        c['stream'].update(maximum_base=240,seed_workers=1,active_fibers=8,max_open=1,
                           box_base_xyz=[[21120,16000,19584],[21888,16768,20352]])
    if method in ('limited','uncapped'):
        c['trace'].update(lazy_lookahead=True,lookahead_parent_cap=32 if method=='limited' else 0,
                          sampling_window_voxels=24 if method=='limited' else 64)
    return c
def work(profile):
    if profile=='warm':
        for method,probe in [('bounded',True),('bounded',False),('limited',True),('uncapped',True),('base',True),('base',False)]:
            yield method,probe,0
    elif profile=='one':
        for m in ('bounded','base','uncapped','limited'):yield m,True,0
    else:
        assert profile in ('two','direct')
        a=('bounded','base','limited','uncapped')
        for i,order in enumerate([a,a[::-1]]):
            for m in order:yield m,profile=='two',i
def valid():
    urls,e=volume()
    a=read(TRACK)
    assert a['box']==BOX and a['keys']==KEYS and a['pins']==signed()
    files=a['objects']
    require(set(files)==set(urls)=={p.relative_to(DATA).as_posix() for p in DATA.rglob('*') if p.is_file()},'input manifest')
    for k,v in files.items():
        p=DATA/k
        require(p.resolve()==p and v['bytes']==p.stat().st_size and sha(p)==v['sha256'],k)
    return files
def buildinfo():
    both={}
    for key,folder in [('checked',D/'modules'),('original',ENTRY/'build')]:
        pair={v:folder/v for v in ('candidate','reference')}
        info=cli.validate(ENTRY/'pinned',ENTRY/'source.json',pair)
        build=read(D/'modules/build.json')['library']
        for name,r in info.items():
            require(build[name][key]==r['fiber_trace'] and build['base'][key]==r['volume'],'build')
        both[key]=info
    return both
def fetch_logs(folder,supply):
    logs={}
    for name in ['volume','fiber_trace']:
        x=folder/(name+'.tsv')
        require(x.is_file(),str(x))
        for s in x.read_text().splitlines():
            k,status=s.split('\t')
            require(k in supply and status=='1','missing input '+k)
            logs.setdefault(k,[]).append(name)
    require(all(any(k.startswith(prefix) for k in logs) for prefix in ('ct.zarr/2/','original/sd2/2/0/')),'missing channel evidence')
    return logs
def readback(folder,c):
    import msgpack
    from vc_reader.reader import decompress_zstd_frame
    m=read(folder/'run.json')
    s=read(folder/'summary.json')
    require(s['complete'] and s['finished_pairs']==s['started_pairs'] and
            s['finished_tiles']==s['total_tiles']==len(c['keys_xyz']),'incomplete')
    require(m['output_schema']=='fiber-stream-attributes-v2' and m['policy']=='neural-volume+width+reverse-v1','format')
    eff=m['config']
    require(all(eff[k]==v for k,v in c.items() if k!='trace') and all(eff['trace'][k]==v for k,v in c['trace'].items()),'configuration')
    schedule=read(folder/'scheduler.json')
    require(schedule['backend']=='native-cooperative-v1' and schedule['options']==eff['stream'],'scheduler')
    files=sorted((folder/'tiles').glob('*.msgpack.zst'))
    names={'_'.join(map(str,k))+'.msgpack.zst' for k in c['keys_xyz']}
    require(names=={p.name for p in files},'tile set')
    lines=[];by_tile={};cross=0
    for p in files:
        page=msgpack.unpackb(decompress_zstd_frame(p.read_bytes(),256<<20),raw=False)
        require(page['coordinate_units']=='base_voxels' and page['version']==2 and page['attribute_schema_version']==1,'units')
        by_tile[p.name]=len(page['pieces'])
        for seg in page['pieces']:
            q=seg['points_base']
            require('fiber_attributes' in seg and 'links' in seg and len(q)>=48 and all(len(pt)==3 and all(math.isfinite(x) and x>=0 for x in pt) for pt in q),'structure')
            sides={tuple(int(t//512) for t in pt) for pt in q}
            if len(sides)>1:cross+=1
            lines.append((len(q),sum(math.dist(a,b) for a,b in zip(q,q[1:]))))
    require(s['pieces']==len(lines)>0,'empty')
    return dict(points=sum(x[0] for x in lines),pieces=len(lines),crossing=cross,maximum=max(x[1] for x in lines),
                length=sum(x[1] for x in lines),by_tile=by_tile,pages={p.name:sha(p) for p in files},summary=s,
                identity=m['identity'],effective=cli.sanitize(eff))
def run(d,j,p,method,probe,cycle,files,builds):
    version='candidate' if method=='bounded' else 'reference'
    key='checked' if probe else 'original'
    module=(D/'modules' if probe else ENTRY/'build')/version
    dest=d/('job-%02d'%j)
    dest.mkdir(exist_ok=True)
    cfg=config(p,method)
    f=dest/'config.json'
    out=dest/'out'
    if not f.exists():rp.write(f,cfg)
    require(read(f)==cfg,'settings')
    env={**os.environ,'VC_BUILD_DIR':str(module)}
    script=ENTRY/'pinned/volume-cartographer/scripts/run_fiber_stream_volume.py'
    stamp=dest/'finished.json'
    if not stamp.exists():
        print('begin',p,method,cycle,key,flush=True)
        require(not out.exists(),'interrupted launch requires a fresh group')
        start=time.monotonic()
        with (dest/'cli.log').open('xb') as o:
            subprocess.run([sys.executable,'-B',script,f,out],stdout=o,env=env,cwd=dest,check=True,timeout=36000)
        elapsed=time.monotonic()-start
        rp.write(stamp,dict(elapsed=elapsed,modules=builds[key][version],method=method,cycle=cycle,probe=probe))
    r=read(stamp)
    require((r['method'],r['cycle'],r['probe'],r['modules'])==(method,cycle,probe,builds[key][version]),'resume')
    r.update(readback(out,cfg),part=dest.name)
    if probe:r['opened']=fetch_logs(dest,files)
    print('done',method,cycle,len(r.get('opened',{})),r['pieces'],r['points'],r['crossing'],round(r['elapsed'],2),round(r['summary']['cpu_seconds'],3),flush=True)
    return r
def main(profile):
    files=valid()
    versions=buildinfo()
    h=sha(P(__file__))
    d=D/(profile+'-'+h[:10])
    d.mkdir(exist_ok=True)
    data=dict(profile=profile,driver=h,complete=False,pins={f.name:sha(f) for f in [TRACK,D/'PLAN.md',D/'inventory_block.py',D/'linkcheck.py',D/'inventory_dense.py',D/'PAD.md',D/'inventory_tail.py',D/'TAIL.md',D/'inventory_guard.py',D/'GUARD.md',
           D/'modules/build.json',ENTRY/'compare_cli.py',ENTRY/'source.json',rp.HERE/TMP]},binaries=versions,rows=[])
    dest=d/'observations.json'
    if dest.exists():
        last=read(dest)
        require(all(last[k]==v for k,v in data.items() if k not in ('complete','rows')),'earlier pin')
    for j,(m,probe,i) in enumerate(work(profile)):
        r=run(d,j,profile,m,probe,i,files,versions)
        data['rows'].append(r)
        rp.write(dest,data)
    data['complete']=True
    if profile=='warm':
        rows=[r for r in data['rows'] if r['method']!='limited']
        assert all(r['pages']==rows[0]['pages'] and cli.cooked(r['summary'])==cli.cooked(rows[0]['summary']) for r in rows)
    rp.write(dest,data)
if __name__=='__main__':
    assert __debug__
    main(sys.argv[1])
