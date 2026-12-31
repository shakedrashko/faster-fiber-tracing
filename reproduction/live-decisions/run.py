"""Verify paired decisions on the ordinary two-worker scheduler and time separate uninstrumented repeats."""
import os,time,statistics,sys,re,subprocess,math,json
from pathlib import Path as P
D=P(__file__).resolve().parent
BASE=D.parent/'sheet-normal'
if not BASE.is_dir():BASE=D.parent/'sheetnormal'
sys.path.insert(0,str(BASE))
import verify as v
from verify import rp,read,require,sha,sig,integrity
W=BASE/'work'
def buildfile():
    p=D/'build.json'
    return p if p.is_file() else D/'build/build.json'
def pins():
    path=buildfile()
    src=read(path)['source']
    for n,h in src.items():
        if n!='Paired.cpp':require(sha(D/n)==h,n)
    return {p.name:sha(p) for p in (P(__file__),D/'PLAN.md',path,BASE/'verify.py')}
def site_order(profile):
    if profile=='small':
        yield 'east','paired',-1
        return
    for j,s in enumerate(['east','north']):
        for name in ('paired','reference'):yield s,name,-1
        methods=['reference','candidate']
        for t in range(2):
            for name in methods[::-1] if (t+j)%2 else methods:yield s,name,t
def input_keys(profile):return {p.as_posix() for p,_,m in rp.declare(profile) if not p.name.startswith('.')}
def check(row,ix,pr,keys,folder=None):
    site,name,t=list(site_order(pr))[ix]
    require((row['site'],row['version'],row['cycle'],row['part'])==(site,name,t,'case-%03d'%ix),'sequence')
    size,limit,_,sites=rp.PROFILE[pr]
    info=row['read'];cfg=info['config'];summary=row['summary']
    active=8 if pr=='small' else 20
    require(summary['complete'] and summary['workers']==2 and summary['active_fiber_limit']==active,'workers')
    require(summary['finished_pairs']==summary['started_pairs']>0 and summary['finished_tiles']==1,'completion')
    require(summary['pieces']==info['records'] and info['vertices']>=48*info['records']>0,'readback')
    require(all(math.isfinite(x) and x>0 for x in (row['elapsed'],summary['wall_seconds'],summary['cpu_seconds'])),'time')
    require(info['tiles']==[list(v.TILES[pr][site])],'seed')
    require((info['sampling_window'],info['lazy'],info['limit'])==(64,False,32),'search mode')
    require(cfg==dict(box_base_xyz=v.box(pr,site),ct_level=2,workers=2,active_fibers=active,seed_workers=1,max_open=1,
                      admit_batch=16,reverse_consistency=True,policy_grid_base=8,decision_base=64,maximum_base=limit),'config')
    key='_'.join(map(str,info['tiles'][0]))+'.msgpack.zst'
    require(list(row['pages'])==[key] and re.fullmatch('[0-9a-f]{64}',row['pages'][key]),'page')
    if t<0:
        q=row['opened']
        require(all(n in keys and b==1 for n,b in q.items()) and all(any(k.startswith(prefix) for k in q)
            for prefix in ['ct.zarr/2/','original/sd2/2/0/']),'missing inputs')
    else:require('opened' not in row,'unexpected probe')
    if name=='paired':
        stats=row['replayed']
        require(row['binary']==read(buildfile())['binaries']['small_Paired'],'binary')
        require(len(stats)==7 and all(type(x)==int and x>=0 for x in stats),'fields')
        ordinary,bounded,full,retained,winners,empty,dense=stats
        require(full>=dense>=retained>=winners>=bounded>0 and empty==0,'invalid audit')
    else:require('replayed' not in row,'separate time and replay')
    if folder:
        f=folder/row['part']
        require(sha(f/'tiles'/key)==row['pages'][key] and read(f/'summary.json')==summary,'disk')
def run(pr):
    dest=D/(pr+'-'+str(time.time_ns()))
    dest.mkdir()
    root=W/('inputs-'+pr)
    if pr=='short':rp.inputs(root,pr)
    else:
        for p,_,r in rp.declare(pr):require(sha(root/p)==r['sha256'],'fixture')
    keys=input_keys(pr)
    d=dict(complete=False,profile=pr,inputs=pins(),code=integrity(),rows=[])
    print(dest.name,flush=True)
    for i,(site,name,t) in enumerate(site_order(pr)):
        size,limit,_,sites=rp.PROFILE[pr]
        active=8 if pr=='small' else 20
        part='case-%03d'%i
        f=dest/part
        exe=D/'build/small_Paired' if name=='paired' else W/'release'/('small_'+name+'_'+('probe' if t<0 else 'plain'))
        cmd=[exe,'volume',site,size,limit,sites[site],f,'main',active,1,2,0,1]
        env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','GLIBC_TUNABLES':'glibc.malloc.tcache_count=65535'}
        st=time.monotonic()
        x=subprocess.run(list(map(str,cmd)),cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=14400)
        elapsed=time.monotonic()-st
        txt=x.stderr.decode('utf-8',errors='replace')
        if x.returncode:print(txt[-920:],flush=True)
        x.check_returncode()
        row=dict(site=site,version=name,cycle=t,part=part,binary=sha(exe),elapsed=elapsed,
                 summary=read(f/'summary.json'),read=read(f/'checked.json'),peak=int((f/'peak-kib').read_text()) if (f/'peak-kib').exists() else None,
                 pages={p.name:sha(p) for p in (f/'tiles').glob('*.msgpack.zst')})
        require(P(row['read']['config'].pop('ct_locator'))==(root/('wide' if pr=='short' else '')/'ct.zarr'),'root')
        if t<0:
            seen={}
            for line in (f/'input-keys.tsv').read_text().splitlines():
                k,h=line.split('\t')
                require(k not in seen,'duplicate')
                seen[k]=int(h)
            row['opened']=seen
            print('missing',[k for k,vv in seen.items() if not vv],flush=True)
        if name=='paired':
            parts=[s.split()[1:] for s in txt.splitlines() if s.startswith('replayed ')]
            require(len(parts)==1,'audit '+txt[-480:])
            row['replayed']=list(map(int,parts[0]))
            print(row['replayed'],flush=True)
        d['rows'].append(row)
        rp.write(dest/'trials.json',d)
        check(row,i,pr,keys,dest)
        print(site,name,t,row['read']['vertices'],round(row['summary']['wall_seconds'],2),flush=True)
    d['complete']=True
    rp.write(dest/'trials.json',d)
def audit(path):
    d=read(path)
    pr=d['profile']
    require(d['complete'] and d['inputs']==pins() and d['code']==integrity() and pr in ('small','short'),'provenance')
    require(len(d['rows'])==len(list(site_order(pr))),'trials')
    earlier,=list((BASE/'reports').glob('run-'+pr+'-*.json'))
    record=read(earlier)
    v.experiment(record)
    bins={(r['version'],r['probe']):r['binary'] for r in record['rows'] if r['workers']==1}
    keys=input_keys(pr)
    for i,row in enumerate(d['rows']):
        check(row,i,pr,keys)
        if row['version']!='paired':require(row['binary']==bins[row['version'],row['cycle']<0],'unverified binary')
    rates={}
    for site in sorted({r['site'] for r in d['rows']}):
        a=[r for r in d['rows'] if r['site']==site]
        q=a[0]['replayed']
        report=dict(replayed=q,channel_fraction=q[-1]/q[2])
        rates[site]=report
        if pr=='small':continue
        for m in ('reference','candidate'):
            rows=[r for r in a if r['version']==m and r['cycle']>=0]
            report[m]=dict(cpu=statistics.mean(x['summary']['cpu_seconds'] for x in rows),
                  wall=statistics.mean(x['summary']['wall_seconds'] for x in rows),
                  vertices=[x['read']['vertices'] for x in rows],repeat_pages=rows[0]['pages']==rows[1]['pages'],
                  repeat_all=sig(rows[0])==sig(rows[1]))
        report['match']=[a[i]['pages']==a[i+1]['pages'] for i in [0,2,4]]
    return rates
if __name__=='__main__':
    assert __debug__
    if sys.argv[1] in ['smoke','run']:run('small' if sys.argv[1]=='smoke' else 'short')
    else:print(json.dumps(audit(P(sys.argv[1])),indent=1,sort_keys=True))
