"""Reproduce an exact paired comparison on the pinned Paris4 fields. Standard library only."""
import argparse,concurrent.futures,hashlib,json,os,platform,re,shutil,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path as P
HERE=P(__file__).resolve().parent
PREFIX=P('volume-cartographer/core')
PIN='521da2e0150349d3cbff46c549b5cec9ed479a37'
DELTA='427248122a088bad7d5b1209ea55c311de3378bb'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,why):
    if not ok:raise RuntimeError(why)
def run(args,**kw):
    return subprocess.run(list(map(str,args)),check=True,**kw)
def capture(args,**kw):
    return run(args,stdout=subprocess.PIPE,text=True,**kw).stdout.strip()
def write(p,data):
    temp=p.with_name(p.name+'.part')
    temp.write_text(json.dumps(data,sort_keys=True,indent=1,allow_nan=False)+'\n',encoding='utf8')
    temp.replace(p)
def integrity():
    files=read(HERE/'checks.json')
    for k,v in files.items():
        p=HERE/k
        require(sha(p)==v,k)
    require(PIN==read(HERE/'patch.json')['pin'],'reference pin')
    return files
def supplement(profile):
    packed=read(HERE/'supplemental.json')
    require(set(packed)==set(PROFILE),'profile list')
    urls={'original':read(HERE/'cases.json')['url']+'/', 'ct.zarr':read(HERE/'ct-files.json')['source']}
    for key,row in packed[profile].items():
        require(re.fullmatch(r'(?:original/sd2/2/0|ct[.]zarr/2)/\d+/\d+/\d+',key),key)
        require(0<row['bytes']<=2**21 and re.fullmatch('[a-f0-9]{64}',row['sha256']),key)
        name,path=key.split('/',1)
        url=urls[name]
        require(url.startswith('https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHercParis4/'),'origin')
        yield P(key),url+path,row
def fixture_items():
    pred=read(HERE/'cases.json')
    ct=read(HERE/'ct-files.json')
    base=pred['url']+'/'
    source=read(HERE/'source.json')
    assert base+'.zattrs'==source['manifest']
    files=pred['files']|{'.zattrs':dict(sha256=source['manifest_sha256'],bytes=523),
                         'sd2/2/.zarray':dict(sha256=pred['zarray_sha256'],bytes=320)}
    for typ,url,items in [('original',base,files),('ct.zarr',ct['source'],ct['files'])]:
        require(url.startswith('https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHercParis4/'),'unexpected origin')
        for k,v in items.items():
            require(re.fullmatch(r'(?:(?:sd2|\d+)/)*(?:\d+|\.(?:zarray|zattrs|zgroup))',k),k)
            require(0<v['bytes']<=2**21,k)
            yield P(typ)/k,url+k,v
    yield from supplement('small')
def fixtures(work,cache=None,fetch=False):
    def one(item):
        rel,url,row=item
        file=work/rel
        require(file.resolve()==file,"symlink")
        def ok(p):return p.is_file() and p.stat().st_size==row['bytes'] and sha(p)==row['sha256']
        if file.exists():
            require(ok(file),str(file))
            return
        file.parent.mkdir(exist_ok=True,parents=True)
        tmp=file.with_name(file.name+'.part')
        require(not tmp.is_symlink(),'symlink')
        if cache is not None:
            original=cache/rel
            require(ok(original),str(original))
            shutil.copyfile(original,tmp)
        elif fetch:
            for i in range(4):
                try:
                    with urllib.request.urlopen(url,timeout=40) as r:
                        require(r.geturl()==url and r.status==200,url)
                        tmp.write_bytes(r.read(row['bytes']+1))
                    require(ok(tmp),str(tmp))
                    break
                except (OSError,RuntimeError):
                    if i==3:raise
                    time.sleep(2**i)
        else:raise FileNotFoundError(file)
        require(ok(tmp),str(file))
        tmp.replace(file)
    items=list(fixture_items())
    require(len(items)==302 and sum(row['bytes'] for _,_,row in items)==228505581,'small manifest')
    with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(one,items))
    # An unrelated chunk in a larger local Zarr could change the sampled halo.
    for root in ('original','ct.zarr'):
        actual={f.relative_to(work) for f in (work/root).rglob('*') if f.is_file()}
        require(actual=={q for q,u,v in items if q.parts[0]==root},'unexpected chunks in '+root)
    for name in ['cases.json','ct-files.json']:
        d=work/name
        if not d.exists():shutil.copyfile(HERE/name,d)
        require(sha(d)==sha(HERE/name),name)
    print('Verified',len(items),'files',sum(row['bytes'] for _,_,row in items),'bytes',flush=True)
def clean_repo(path,pin,sub):
    require(capture(['git','-C',path,'rev-parse','HEAD'])==pin,str(path)+' wrong revision')
    run(['git','-C',path,'diff','--quiet','HEAD','--',*sub])
def shadow(villa,where):
    # Apply only to private copies of the affected files.
    entry=read(HERE/'patch.json')
    patch=HERE/'with-tests.patch'
    policy=HERE/'ordered-workers.patch'
    stream='src/fiber_tracer/FiberStreamVolume.cpp'
    entry['source'][stream]='c1870c5c533c27a500c1842b6a6ee5c7d56b4dd574b9143efc6724b5d0f71072'
    entry['changed'][stream]='7f0cca80f1fc5ef25ffd187f322d9f14547646b1859dd74b85dae97fb398ecca'
    eligible=list(entry['source'])+['test/test_fiber_prediction_channels.cpp']
    for name in eligible:
        src=villa/PREFIX/name
        if name in entry['source']:require(sha(src)==entry['source'][name],name)
    run(['git','-C',villa,'apply','--check',patch,policy])
    def check(directory):
        for k,v in entry['changed'].items():require(sha(directory/PREFIX/k)==v,k)
        require((directory/PREFIX/eligible[-1]).is_file(),'test')
    if not where.exists():
        temp=P(tempfile.mkdtemp(prefix='patch-',dir=where.parent))
        for k in eligible:
            p=temp/PREFIX/k
            p.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(villa/PREFIX/k,p)
        env={**os.environ,'GIT_CEILING_DIRECTORIES':str(where.parent)}
        run(['git','apply','--no-index',patch,policy],cwd=temp,env=env)
        check(temp)
        temp.rename(where)
    check(where)
def items(profile):
    base=read(HERE/'extended.json')
    require(base['complete'] and sorted(base['sites'])==['east','north'],'site manifest')
    extra=read(HERE/'extra.json') if profile=='long' else {}
    require(not extra or extra['complete'],'halo manifest')
    for key,origin,meta in fixture_items():
        if key.name.startswith('.'):yield key,origin,meta
    urls={'prediction':read(HERE/'cases.json')['url']+'/','ct':read(HERE/'ct-files.json')['source']}
    for label,pre in [('ct','ct.zarr'),('prediction','original')]:
        require(urls[label].startswith('https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHercParis4/'),'origin')
        require(set(base[label]).isdisjoint(extra.get(label,{})),'repeated keys')
        for k,v in (base[label]|extra.get(label,{})).items():
            require(re.fullmatch(r'(?:sd2/2/0|2)/\d+/\d+/\d+',k),'block')
            require(0<v['bytes']<=2**21 and re.fullmatch('[a-f0-9]{64}',v['sha256']),k)
            yield P(pre)/k,urls[label]+k,v
    yield from supplement(profile)
def inputs(root,profile,fetch=False,cache=None):
    directory=root/'wide' if profile=='short' else root
    manifest=directory/('extended.json' if profile=='short' else 'start.json')
    directory.mkdir(exist_ok=True,parents=True)
    if not manifest.exists():shutil.copyfile(HERE/'extended.json',manifest)
    require(sha(manifest)==sha(HERE/'extended.json'),'site file')
    listed=list(items(profile))
    require(len({k for k,_,_ in listed})==len(listed),'duplicate block')
    def one(args):
        k,url,m=args
        dst=directory/k
        require(dst.resolve()==dst,'symlink')
        def good(p):return p.is_file() and p.stat().st_size==m['bytes'] and sha(p)==m['sha256']
        if dst.exists():
            require(good(dst),str(dst))
            return
        dst.parent.mkdir(exist_ok=True,parents=True)
        temp=dst.with_name(dst.name+'.part')
        require(not temp.is_symlink(),str(temp))
        if cache:
            require(good(cache/k),str(k))
            shutil.copyfile(cache/k,temp)
        elif fetch:
            for j in range(4):
                try:
                    with urllib.request.urlopen(url,timeout=50) as r:
                        require(r.geturl()==url and r.status==200,url)
                        temp.write_bytes(r.read(m['bytes']+1))
                    require(good(temp),str(k))
                    break
                except (OSError,RuntimeError):
                    if j>=3:raise
                    time.sleep(2**j)
        else:raise FileNotFoundError(dst)
        require(good(temp),str(k))
        temp.replace(dst)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:list(pool.map(one,listed))
    expected={k for k,url,m in listed}
    actual={f.relative_to(directory) for p in ('original','ct.zarr') for f in (directory/p).rglob('*') if f.is_file()}
    require(actual==expected,'fixture mismatch')
    print(profile,len(expected),'verified',sum(v['bytes'] for _,_,v in listed),'bytes',flush=True)
    return {str(k) for k in expected if not k.name.startswith('.')}
def configure(a):
    clean_repo(a.villa,PIN,[PREFIX,'vc_reader','vc_object_store'])
    clean_repo(a.delta,DELTA,['.'])
    d=a.work/'release'
    shadow(a.villa,a.work/'patched')
    require((a.reader/'libvc_reader_native.a').is_file(),'Expected a static vc_reader build')
    run(['cmake','-S',HERE,'-B',d,'-G','Ninja','-DCMAKE_BUILD_TYPE=Release',
         '-DVILLA='+str(a.villa),'-DREADER='+str(a.reader),'-DDELTA='+str(a.delta),
         '-DSHADOW='+str(a.work/'patched')])
    run(['cmake','--build',d,'--parallel',a.jobs])
    return d
def declare(profile):
    return list(fixture_items() if profile=='small' else items(profile))
def prepare(a):
    root=a.work/('inputs-'+a.profile)
    root.mkdir(exist_ok=True)
    if a.profile=='small':fixtures(root,cache=a.cache,fetch=a.fetch)
    else:inputs(root,a.profile,fetch=a.fetch,cache=a.cache)
    return root
PROFILE={'small':(128,240,8,{'east':1,'west':2,'north':5,'south':6}),
         'short':(512,384,8,{'east':1,'north':0}),
         'long':(512,64000,10,{'east':1})}
def sig(r):
    settings={k:v for k,v in r['read']['config'].items() if k not in ('ct_locator','workers','ordered_workers')}
    readout={k:v for k,v in r['read'].items() if k not in ('sampling_window','lazy','limit')}
    counters={k:v for k,v in r['summary'].items() if 'seconds' not in k and k not in ('workers','busy_workers','queued_jobs')}
    return dict(pages=r['pages'],read=dict(readout,config=settings),summary=counters)
def validate(row,profile,site):
    size,limit,active,sites=PROFILE[profile]
    s=row['summary']
    q=row['read']
    cfg=q['config']
    require(s['complete'] and s['finished_pairs']==s['started_pairs']>0,'incomplete')
    require(s['finished_tiles']==len(row['pages'])==1 and s['pieces']==q['records'],'invalid counts')
    require(q['vertices']>=48*q['records'] and len(q['tiles'])==1,'invalid tile')
    if size==512:require(q['tiles']==[read(HERE/'extended.json')['sites'][site]['key']],'tile')
    require(cfg['active_fibers']==s['active_fiber_limit']==active and cfg['maximum_base']==limit,'workload')
    require(cfg['ct_level']==2 and cfg['reverse_consistency'] and cfg['decision_base']==64 and cfg['policy_grid_base']==8,'policy')
    require(cfg['seed_workers']==1 and cfg['max_open']==1 and cfg['admit_batch']==16,'stream')
    require(cfg['workers']==row['workers']==s['workers'] and bool(cfg.get('ordered_workers',False))==(row['workers']>1),'workers')
    win,lazy,parents={'main':(64,False,32),'uncapped':(64,True,0),'lazy':(64,True,32),
                      'cap64':(64,True,64),'mini':(24,False,32),'mini-lazy':(24,True,32)}[row['mode']]
    require((q['sampling_window'],q['lazy'],q['limit'])==(win,lazy,parents),'trace mode')
    for name,hashval in row['pages'].items():
        require(name.endswith('.msgpack.zst') and re.fullmatch('[a-f0-9]{64}',hashval),'packed page')
    for k in ['cpu_seconds','wall_seconds']:require(0<s[k]<60*60*12,'time')
def call(a,base,root,out,allowed,site,v,mode='main',w=1,probe=False):
    size,limit,active,sites=PROFILE[a.profile]
    require(site in sites,'uncovered site')
    require(not probe or w==1,'unexpected probe')
    prefix='long' if a.profile=='long' else 'small'
    exe=base/(prefix+'_'+v+'_'+('probe' if probe else 'plain' if w==1 else 'policy'))
    require(not out.exists(),'output exists')
    cmd=[exe,'volume',site,size,limit,sites[site],out,mode,active,1,w,int(w>1),1]
    env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','GLIBC_TUNABLES':'glibc.malloc.tcache_count=65535'}
    start=time.monotonic()
    run(cmd,cwd=root,env=env,timeout=43200,stdout=subprocess.DEVNULL)
    dt=time.monotonic()-start
    r=dict(site=site,version=v,mode=mode,probe=probe,workers=w,binary=sha(exe),elapsed=dt,
           summary=read(out/'summary.json'),read=read(out/'checked.json'),
           pages={p.name:sha(p) for p in (out/'tiles').glob('*.msgpack.zst')})
    require(r['read']['config'].pop('ct_locator').endswith('ct.zarr'),'unexpected volume')
    if (out/'peak-kib').is_file():r['peak_kib']=int((out/'peak-kib').read_text())
    validate(r,a.profile,site)
    if probe:
        keys={}
        for line in (out/'input-keys.tsv').read_text().splitlines():
            k,status=line.split('\t')
            require(k not in keys and k in allowed and status=='1','missing, duplicated or unverified input '+k)
            keys[k]=status
        require(all(any(k.startswith(p) for k in keys) for p in ('ct.zarr/2/','original/sd2/2/0/')),'empty channels')
        r['opened']=sorted(keys)
    print(site,mode,v,'audit' if probe else 'timing',w,r['read']['vertices'],
          '%.3fs'%r['summary']['wall_seconds'],next(iter(r['pages'].values()))[:12],flush=True)
    return r
def measures(a,base,root):
    out=a.work/('run-'+a.profile+'-'+str(time.time_ns()))
    out.mkdir(exist_ok=False)
    allowed={str(k) for k,_,_ in declare(a.profile) if not k.name.startswith('.')}
    take=a.sites if a.sites else list(PROFILE[a.profile][-1])
    require(len(set(take))==len(take) and set(take)<=set(PROFILE[a.profile][-1]),'site')
    rec=dict(complete=False,pin=PIN,source=integrity(),profile=a.profile,sites=take,repeats=a.repeats,rows=[],
             compiler=capture(['c++','--version']).splitlines()[0],libc=platform.libc_ver(),arch=platform.machine())
    report=out/'observations.json'
    for i,site in enumerate(take):
        def invoke(v,mode='main',w=1,audit=False):
            part='case-%03d'%len(rec['rows'])
            row=call(a,base,root,out/part,allowed,site,v,mode,w,audit)
            rec['rows'].append(dict(row,part=part))
            write(report,rec)
            return row
        probes=[invoke(v,audit=True) for v in ('candidate','reference')]
        ref=sig(probes[1])
        require(sig(probes[0])==ref,'probed pair differs')
        if a.probe_only:continue
        for cycle in range(a.repeats):
            vv=['candidate','reference']
            if (i+cycle)%2:vv.reverse()
            for v in vv:
                t=invoke(v)
                require(sig(t)==ref,v+' differs from audit')
        if a.scheduler:
            for _ in range(2):
                t=invoke('candidate',w=2)
                require(sig(t)==ref,'ordered schedule differs')
        if a.controls:
            for v,mode in [('reference','uncapped'),('reference','lazy'),('reference','cap64'),('candidate','mini'),('reference','mini-lazy')]:
                alt=invoke(v,mode,audit=True)
                t=invoke(v,mode)
                require(sig(alt)==sig(t),'control audit mismatch')
                print('same page',t['pages']==ref['pages'],'same counters and page',sig(t)==ref,flush=True)
    rec['complete']=True
    write(report,rec)
    print(report,flush=True)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['build','inputs','run','verify'])
    parser.add_argument('--work',type=P,required=True)
    parser.add_argument('--profile',choices=PROFILE,default='small')
    for k in ('villa','reader','delta'):parser.add_argument('--'+k,type=P)
    source=parser.add_mutually_exclusive_group()
    source.add_argument('--cache',type=P,help='local directory containing original/ and ct.zarr/')
    source.add_argument('--fetch',action='store_true',help='fetch only the declared input files')
    parser.add_argument('--jobs',type=int,default=1)
    parser.add_argument('--sites',nargs='+')
    parser.add_argument('--repeats',type=int,choices=range(1,6),default=1)
    for k in ('probe-only','controls','scheduler'):parser.add_argument('--'+k,action='store_true')
    a=parser.parse_args()
    require(not (a.scheduler and a.profile=='long'),'ordered scheduler is only tested on bounded traces')
    require(not (a.probe_only and (a.scheduler or a.controls)),'probe options')
    require(a.jobs>=1,'jobs')
    for k in ('work','villa','reader','delta','cache'):
        if getattr(a,k):setattr(a,k,getattr(a,k).expanduser().resolve())
    integrity()
    for profile in PROFILE:
        records=declare(profile)
        require(len({k for k,_,_ in records})==len(records),'duplicate halo block')
        print(profile,len(records),sum(v['bytes'] for _,_,v in records),flush=True)
    if a.action=='verify':return
    a.work.mkdir(exist_ok=True,parents=True)
    if a.action=='inputs':
        prepare(a)
        return
    require(all([a.villa,a.delta,a.reader]),'--villa, --reader and --delta required')
    exe=configure(a)
    if a.action=='run':measures(a,exe,prepare(a))
if __name__=='__main__':main()
