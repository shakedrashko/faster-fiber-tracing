"""Paired upstream command timings over 64 contiguous 512^3 tiles."""
from region import *
import subprocess,math,statistics
sys.path.insert(0,str(BASE/'capped'))
import connected as cc
from connected import launch
THREADS=4
SEQ=('candidate','reference','reference','candidate')
CHANNELS=('limited','base')
INPUT=D/'input'
def inventory(extra):
    files=confirm()
    for k,v in extra.items():
        assert k not in files and m.hs(v['sha256']) and 0<v['bytes']<=2**21
        url(k)
        files[k]=v
    return files
def pin():
    paths=(P(__file__),D/'PLAN.md',INDEX,cc.D/'bridge.json',cc.D/'connected.py',launch.D/'launch.py',
           launch.D/'measure.py',m.TEMPLATE,cc.D/'with-tests.patch')
    return {p.name:sha(p) for p in paths}
def build_config(mode):
    launch.DATA=INPUT
    c=launch.config('two',mode)
    c['keys_xyz']=KEYS
    c['stream'].update(workers=THREADS,active_fibers=10*THREADS,box_base_xyz=BOX)
    return c
def expected(mode):
    c=m.frame(THREADS,mode)
    c['keys_xyz']=KEYS
    c['stream']['box_base_xyz']=BOX
    return c
def check_row(row,i,mode,mods,files):
    tag=SEQ[i]
    assert row['part']=='job-%02d'%i and row['method']==tag and row['cycle']==i//2
    assert row['probe'] and row['modules']==mods['modules'][tag] and row['effective']==expected(mode)
    names={'_'.join(map(str,k))+'.msgpack.zst' for k in KEYS}
    assert names==set(row['pages'])==set(row['by_tile']) and len(names)==64
    assert m.hs(row['identity']) and all(m.hs(h) for h in row['pages'].values())
    assert set(row['opened'])<=set(files) and all(v and set(v)<={'fiber_trace','volume'} for v in row['opened'].values())
    assert all(any(k.startswith(t) for k in row['opened']) for t in (H,T))
    s=row['summary']
    assert s['complete'] and s['workers']==THREADS and 0<s['peak_active_fibers']<=s['active_fiber_limit']==THREADS*10
    assert not s['active_fibers'] and s['finished_tiles']==s['total_tiles']==64
    assert s['started_pairs']==s['finished_pairs']>0 and s['reverse_checks']>0
    assert row['elapsed']>=s['wall_seconds']>0 and s['cpu_seconds']>0
    assert row['pieces']==s['pieces']==sum(row['by_tile'].values())>0 and row['points']>=48*row['pieces']
    assert 0<row['crossing']<=row['pieces'] and math.isclose(row['length'],s['kept_base'],rel_tol=1.e-7)
    times=[x[0] for x in row['progress']]
    assert all(0<t<s['wall_seconds'] for t in times) and times==sorted(set(times))
    assert all(0<=a<=THREADS*10 and 0<=b<=THREADS and 0<=c<=64 and 0<=d<=s['finished_pairs'] for t,a,b,c,d in row['progress'])
def verify(doc,partial=False):
    assert doc['pins']==pin() and doc['mode'] in CHANNELS
    assert doc['build']==read(cc.D/'bridge.json')['build'] and doc['build']['pins']==cc.pin()
    assert doc['build']['source']==cc.TRACE and sha(cc.D/'with-tests.patch')==cc.PATCH
    files=inventory(doc['extra'])
    rows=doc['rows']
    assert 0<len(rows)<=4 and (partial or doc['complete'] and len(rows)==4)
    assert len({a['identity'] for a in rows})==len({a['summary']['seed_candidates'] for a in rows})==1
    stats=[]
    for i,r in enumerate(rows):
        check_row(r,i,doc['mode'],doc['build'],files)
        s=r['summary'];q=r['progress']
        stats.append(dict(m.timing(r),peak=s['peak_active_fibers'],samples=len(q),
            avg_active=statistics.fmean(t[1] for t in q) if q else None,
            avg_busy=statistics.fmean(t[2] for t in q) if q else None))
    paired={}
    if len(rows)==4:
        for name in m.METRICS:
            a,b,c,d=[r[name] for r in stats]
            x=statistics.fmean([b,c]);y=statistics.fmean([a,d])
            paired[name]=dict(original=x,extended=y,ratio=x/y,saved=1-y/x,orders=[b/a,c/d])
    return dict(jobs=stats,unique_blocks=len(set().union(*(q['opened'] for q in rows))),paired=paired)
def launch_group(mode):
    assert mode in CHANNELS
    extra=read(D/'extra.json') if (D/'extra.json').is_file() else {}
    cache=inventory(extra)
    assert set(cache)=={p.relative_to(INPUT).as_posix() for p in INPUT.rglob('*') if p.is_file()}
    for k,v in cache.items():
        f=INPUT/k
        assert f.resolve()==f and f.stat().st_size==v['bytes'] and sha(f)==v['sha256'],k
    mods,dirs=cc.load_modules()
    cfg=build_config(mode)
    group=mode+'-'+m.digest([pin(),extra])[:12]
    root=D/group
    root.mkdir(exist_ok=True)
    stamp=root/'partial.json'
    doc=dict(build=mods,mode=mode,group=group,extra=extra,pins=pin(),complete=False,rows=[])
    script=cc.ENTRY/'pinned/volume-cartographer/scripts/run_fiber_stream_volume.py'
    for i,tag in enumerate(SEQ):
        dest=root/('job-%02d'%i)
        dest.mkdir(exist_ok=True)
        done=dest/'verified.json'
        if done.exists():
            r=read(done)
            assert all(sha(dest/'out/tiles'/k)==h for k,h in r['pages'].items())
        else:
            f=dest/'config.json';out=dest/'out'
            assert not out.exists(),'interrupted run, use a new group'
            rp.write(f,cfg)
            env={**os.environ,'VC_BUILD_DIR':str(dirs[tag])}
            print(group,i,tag,'start',flush=True)
            start=time.monotonic()
            log=dest/'cli.log'
            with log.open('xb') as s:
                subprocess.run([sys.executable,'-B',script,f,out],env=env,cwd=dest,stdout=s,check=True,timeout=28000)
            dt=time.monotonic()-start
            missing=set()
            for ch in ('volume','fiber_trace'):
                for line in (dest/(ch+'.tsv')).read_text().splitlines():
                    k,code=line.split('\t')
                    if code!='1' or k not in cache:missing.add(k)
            if missing:
                rp.write(dest/'missing.json',sorted(missing))
                raise RuntimeError('Missing %d reads, launch excluded'%len(missing))
            progress=[]
            for line in log.read_text().splitlines():
                if not line.startswith('{'):continue
                q=json.loads(line)
                if 'active_fibers' not in q or q.get('complete',False):continue
                progress.append([q[k] for k in ('wall_seconds','active_fibers','busy_workers','finished_tiles','finished_pairs')])
            r=dict(part=dest.name,method=tag,cycle=i//2,probe=True,modules=mods['modules'][tag],elapsed=dt,
                   opened=launch.fetch_logs(dest,cache),progress=progress,**launch.readback(out,cfg))
            rp.write(done,r)
        check_row(r,i,mode,mods,cache)
        doc['rows'].append(r);rp.write(stamp,doc)
        print(group,i,tag,round(r['elapsed'],2),r['pieces'],r['points'],len(r['progress']),flush=True)
    doc['complete']=True
    doc['result']=verify(doc)
    rp.write(D/(mode+'.json'),doc)
if __name__=='__main__':
    assert __debug__ and sys.argv[1] in ('run','check') and sys.argv[2] in CHANNELS
    mode=sys.argv[2]
    if sys.argv[1]=='run':launch_group(mode)
    doc=read(D/(mode+'.json'))
    assert doc['result']==verify(doc)
    print(doc['result']['paired']['command'])
