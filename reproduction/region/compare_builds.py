"""Run two existing Volume Cartographer builds on the same bounded local configuration.

The supplied checkout and both extension builds must be trusted. Supply absolute
paths in the resolved JSON. Use one tracing and one seeding worker if testing byte
equality. For multiple workers compare repeatability and inspect the outputs.
"""
import argparse,hashlib,json,math,os,statistics,subprocess,sys,time
from pathlib import Path

def check(ok,message):
    if not ok:raise ValueError(message)

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def read(f):
    return json.loads(f.read_bytes())

def libraries(root):
    result={}
    for name in ('volume','fiber_trace'):
        paths=list((root/'python/vc').glob(name+'.*.so'))
        check(len(paths)==1,'expected exactly one '+name+' extension in '+str(root/'python/vc'))
        result[name]=digest(paths[0])
    return result

def bounded(cfg):
    check(isinstance(cfg,dict),'expected a resolved configuration')
    stream=cfg['stream']
    keys=cfg['keys_xyz']
    check(keys and all(len(k)==3 and all(type(v)==int and v>=0 for v in k) for k in keys),'specify numeric tiles')
    names={'_'.join(map(str,k))+'.msgpack.zst' for k in keys}
    check(len(names)==len(keys),'duplicate tile')
    check(len(stream['box_base_xyz'])==2 and all(len(v)==3 for v in stream['box_base_xyz']),'set a travel box')
    for path in [cfg['prediction_manifest'],stream['ct_locator']]:
        check(Path(path).is_absolute() and Path(path).exists(),'use absolute local input paths')
    check(cfg.get('cache_bytes')!='auto','remove the string-valued cache_bytes option in the pinned example')
    return names

def observe(folder,names,cfg,elapsed):
    out=folder/'out'
    meta=read(out/'run.json')
    s=read(out/'summary.json')
    effective=meta['config']
    for k,v in cfg.items():
        if k=='trace':
            check(all(effective[k][key]==x for key,x in v.items()),'changed search options')
        else:check(effective[k]==v,'changed configuration at '+k)
    check(meta['output_schema']=='fiber-stream-attributes-v2','unexpected output schema')
    sched=read(out/'scheduler.json')
    check(sched['backend']=='native-cooperative-v1' and sched['options']==effective['stream'],'unexpected scheduler')
    check(s['complete'] and s['total_tiles']==s['finished_tiles']==len(names),'unfinished tiles')
    check(s['finished_pairs']==s['started_pairs']>0 and s['pieces']>0,'no completed trace')
    check(0<s['wall_seconds']<=elapsed and math.isfinite(elapsed),'invalid duration')
    pages={f.name:digest(f) for f in sorted((out/'tiles').glob('*.msgpack.zst'))}
    check(set(pages)==names,'unexpected page set')
    row={'seconds':elapsed,'pages':pages,'run_id':meta['identity'],'policy':meta['policy'],
         'parameters':hashlib.sha256(json.dumps(effective,sort_keys=True).encode()).hexdigest()}
    for k in ('seed_candidates','finished_pairs','pieces','kept_base','wall_seconds','cpu_seconds','peak_active_fibers','workers'):
        row[k]=s[k]
    return row

def summarize(rows):
    check([r['build'] for r in rows]==['reference','patched','patched','reference'],'order')
    for k in ('run_id','parameters','policy','workers','seed_candidates'):
        check(len({r[k] for r in rows})==1,'different '+k)
    names=set(rows[0]['pages'])
    check(all(set(r['pages'])==names for r in rows),'tile set')
    pairs={}
    for i in range(3):
        for j in range(i+1,4):
            pairs[str(i)+'-'+str(j)]=sum(rows[i]['pages'][k]==rows[j]['pages'][k] for k in names)
    def avg(k):return statistics.fmean(v['seconds'] for v in rows if v['build']==k)
    a,b=avg('reference'),avg('patched')
    return dict(reference_seconds=a,patched_seconds=b,ratio=a/b,percent_saved=100*(1-b/a),
        ratios_by_order=[rows[i]['seconds']/rows[j]['seconds'] for i,j in [(0,1),(3,2)]],
        tile_count=len(names),identical_tiles_by_pair=pairs,all_pages_identical=min(pairs.values())==len(names))

def run(args):
    runner=args.villa/'volume-cartographer/scripts/run_fiber_stream_volume.py'
    check(runner.is_file(),'missing upstream launcher')
    builds={'reference':args.reference,'patched':args.patched}
    hashes={k:libraries(p) for k,p in builds.items()}
    check(hashes['reference']['fiber_trace']!=hashes['patched']['fiber_trace'],'identical tracer binaries')
    data=args.config.read_bytes()
    cfg=json.loads(data)
    names=bounded(cfg)
    args.out.mkdir()
    frozen=args.out/'config.json'
    frozen.write_bytes(data)
    report=dict(modules=hashes,launcher=digest(runner),configuration=digest(frozen),runs=[])
    for i,key in enumerate(('reference','patched','patched','reference')):
        folder=args.out/str(i)
        folder.mkdir()
        check(digest(frozen)==report['configuration'] and digest(runner)==report['launcher'] and
              hashes[key]==libraries(builds[key]),'build, configuration or launcher changed')
        env=dict(os.environ,VC_BUILD_DIR=str(builds[key]),PYTHONDONTWRITEBYTECODE='1')
        with (folder/'log.txt').open('xb') as log:
            start=time.monotonic()
            subprocess.run([sys.executable,'-B',runner,frozen,folder/'out'],cwd=folder,env=env,
                           stdout=log,check=True)
            dt=time.monotonic()-start
        row=observe(folder,names,cfg,dt)
        report['runs'].append(dict(row,build=key))
        print(i,key,round(dt,3),'seconds,',row['pieces'],'pieces',flush=True)
    report['comparison']=summarize(report['runs'])
    (args.out/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf8')
    print(json.dumps(report['comparison'],indent=2))
    if not report['comparison']['all_pages_identical']:
        print('Some pages differ. Check repeat variation, path geometry and downstream import before drawing quality conclusions.')
        if args.require_equal:raise SystemExit(2)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('villa','reference','patched','config','out'):
        parser.add_argument('--'+key,type=lambda p:Path(p).expanduser().resolve(),required=True)
    parser.add_argument('--require-equal',action='store_true',help='Return status 2 for any differing tile bytes')
    run(parser.parse_args())
