"""Use the unmodified Paris 4 Python launcher on the paired replay fixture.
Run in a Linux analysis environment with the pinned Python modules and both builds.
"""
from pathlib import Path as P
import json,os,sys,hashlib,time,subprocess,argparse
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,obj):
    t=p.with_name(p.name+'.part')
    t.write_text(json.dumps(obj,allow_nan=False,sort_keys=True,indent=1)+'\n',encoding='utf8')
    t.replace(p)
def validate(source,pin,builds):
    data=load(pin)
    require(data['pin']=='521da2e0150349d3cbff46c549b5cec9ed479a37','revision')
    for k,h in data['files'].items():
        b=(source/k).read_bytes()
        require(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==h,k)
    info={}
    for version,root in builds.items():
        info[version]={}
        for module in ('volume','fiber_trace'):
            paths=list((root/'python/vc').glob(module+'.*.so'))
            require(len(paths)==1,str(paths))
            info[version][module]=sha(paths[0])
    require(info['reference']['fiber_trace']!=info['candidate']['fiber_trace'],'identical binaries')
    return info
def config(code,profile,site,inputs):
    from verify import PROFILE,TILES,box
    core,dist,active,sites=PROFILE[profile]
    require(site in sites,'site')
    text=(code/'paris4-trace.template.txt').read_text()
    c=json.loads(text.replace('$'+'{TRACE_ACTIVE_FIBERS}',str(active)).replace('$'+'{TRACE_WORKERS}','1'))
    require(len(c['trace'])==41 and not c['trace']['lazy_lookahead'] and not c.get('normal_manifest'),'public recipe')
    # PR-independent issue in the pinned public example. The binding expects
    # an optional unsigned integer, not the string "auto". Request its default.
    require(c.pop('cache_bytes')=='auto','cache template changed')
    c['prediction_manifest']=str(inputs/'original'/'.zattrs')
    attrs=load(inputs/'original'/'.zattrs')['lasagna']
    require(attrs['groups']['sd2']['channels']==['presence','nx','ny','width','sheet_nx','sheet_ny'],'channel order')
    c['source_identity']='fixture:'+sha(inputs/'original'/'.zattrs')
    c['chunks']['core_base']=core
    c['keys_xyz']=[list(TILES[profile][site])]
    c['stream'].update(seed_workers=1,box_base_xyz=box(profile,site),ct_locator=str(inputs/'ct.zarr'),
                       admit_batch=16,max_open=1,maximum_base=dist)
    return c
def cooked(s):
    return {k:v for k,v in s.items() if 'seconds' not in k and k not in ('workers','busy_workers','queued_jobs')}
def sanitize(cfg):
    c=json.loads(json.dumps(cfg))
    c['prediction_manifest']='original/.zattrs'
    c['stream']['ct_locator']='ct.zarr'
    return c
def runone(v,cfg,file,src,build,folder):
    import msgpack
    from vc_reader.reader import decompress_zstd_frame
    require(not folder.exists(),'new run required')
    env={**os.environ,'VC_BUILD_DIR':str(build),'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OMP_NUM_THREADS':'1',
         'PYTHONDONTWRITEBYTECODE':'1'}
    script=src/'volume-cartographer/scripts/run_fiber_stream_volume.py'
    start=time.monotonic()
    with (folder.parent/(folder.name+'.out')).open('xb') as out:
        subprocess.run([sys.executable,'-B',str(script),str(file),str(folder)],env=env,check=True,stdout=out,timeout=43200)
    elapsed=time.monotonic()-start
    manifest=load(folder/'run.json')
    s=load(folder/'summary.json')
    require(s['complete'] and s['finished_tiles']==1 and s['started_pairs']==s['finished_pairs']>0,'incomplete')
    require(manifest['output_schema']=='fiber-stream-attributes-v2','schema')
    saved=manifest['config']
    require(all(saved[k]==cfg[k] for k in cfg if k!='trace'),'different launcher options')
    require(all(saved['trace'].get(k)==x for k,x in cfg['trace'].items()),'effective trace changed')
    require(manifest['policy']=='neural-volume+width+reverse-v1','policy')
    sched=load(folder/'scheduler.json')
    require(sched['backend']=='native-cooperative-v1' and sched['options']==saved['stream'],'native backend')
    files=sorted((folder/'tiles').glob('*.msgpack.zst'))
    require(len(files)==1,'page count')
    p=files[0]
    require(p.name=='_'.join(map(str,cfg['keys_xyz'][0]))+'.msgpack.zst','wrong tile')
    page=msgpack.unpackb(decompress_zstd_frame(p.read_bytes(),256<<20),raw=False)
    require(page['coordinate_units']=='base_voxels' and page['version']==2 and page['attribute_schema_version']==1,'units')
    pieces=page['pieces']
    require(len(pieces)==s['pieces'] and all(len(q['points_base'])>=48 for q in pieces),'piece count')
    row=dict(version=v,pages={p.name:sha(p)},summary=s,points=sum(len(q['points_base']) for q in pieces),
             elapsed=elapsed,identity=manifest['identity'],effective=sanitize(saved),policy=manifest['policy'],
             entry=sha(script))
    print(v,round(elapsed,3),round(s['wall_seconds'],3),s['pieces'],row['points'],sha(p)[:16],flush=True)
    return row
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['replay','work','source','reference','candidate','out','pin']:
        p.add_argument('--'+k,type=P,required=True)
    p.add_argument('--profile',choices=['small','short','long'],default='small')
    p.add_argument('--sites',nargs='+')
    p.add_argument('--repeats',type=int,choices=range(1,6),default=1)
    args=p.parse_args()
    sys.path.insert(0,str(args.replay.resolve()))
    from verify import rp,TILES,integrity
    require(rp.HERE==args.replay.resolve()/'code','unexpected code')
    inventory=integrity()
    builds={k:getattr(args,k).resolve() for k in ('reference','candidate')}
    source=args.source.resolve()
    modules=validate(source,args.pin,builds)
    profile=args.profile
    inputs=args.work.resolve()/('inputs-'+profile)
    if profile=='short':inputs=inputs/'wide'
    listed={k.as_posix():v for k,u,v in rp.declare(profile)}
    actual={f.relative_to(inputs).as_posix() for k in ('ct.zarr','original') for f in (inputs/k).rglob('*') if f.is_file()}
    require(set(listed)==actual,'fixture list')
    for k,rec in listed.items():
        q=inputs/k
        require(q.stat().st_size==rec['bytes'] and sha(q)==rec['sha256'],k)
    take=args.sites or list(TILES[profile])
    require(len(take)==len(set(take)) and set(take)<=set(TILES[profile]),'site')
    root=args.out.resolve()
    root.mkdir(exist_ok=False,parents=True)
    info=dict(complete=False,files=inventory,module_sha=modules,launcher_pin=sha(args.pin),
              driver=sha(P(__file__)),profile=profile,sites=take,repeats=args.repeats,rows=[])
    report=root/'cli.json'
    for j,site in enumerate(take):
        cfg=config(rp.HERE,profile,site,inputs)
        file=root/(site+'.json')
        save(file,cfg)
        ref=None
        for i in range(args.repeats):
            order=['reference','candidate']
            if (i+j)%2:order.reverse()
            for k in order:
                folder=root/(site+'-'+str(i)+'-'+k)
                print('launch',site,i,k,flush=True)
                row=runone(k,cfg,file,source,builds[k],folder)
                row.update(site=site,repeat=i,folder=folder.name)
                key=row['pages'],cooked(row['summary']),row['points'],row['identity'],row['effective']
                if ref is None:ref=key
                require(key==ref,'launcher results differ')
                info['rows'].append(row)
                save(report,info)
    info['complete']=True
    save(report,info)
    print(root.name,'passed',len(info['rows']),flush=True)
if __name__=='__main__':main()
