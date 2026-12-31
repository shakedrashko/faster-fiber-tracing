"""Stress the integrated patch with the published full-search settings."""
from pathlib import Path as P
import sys,itertools,time,subprocess,os,math,re
from statistics import fmean
HERE=P(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'capped'))
import connected as cc
from connected import measure,launch,read,sha,rp
DATA=HERE/'trial.json'
KEYS=[list(k) for k in itertools.product(*(range(x//128-1,x//128+1) for x in measure.MID))]
A,B='reference','candidate'
ORDER=[(8,k) for k in (A,B,B,A)]+[(2,k) for k in (B,A,A,B)]
def stamps():
    return {f.name:sha(f) for f in [HERE/'trial.py',HERE/'PLAN.md',cc.D/'connected.py',cc.D/'bridge.json',
       launch.D/'launch.py',launch.D/'measure.py',launch.D/'guard.json',measure.TEMPLATE]}
def effective(c,n):
    c['keys_xyz']=KEYS
    c['stream'].update(workers=n,active_fibers=10*n)
    c['chunks']['core_base']=128
    return c
def checkrow(r,i,mods,files):
    n,key=ORDER[i]
    assert r['part']=='job-%02d'%i and r['method']==key and r['threads']==n
    assert r['modules']==mods['modules'][key] and r['effective']==effective(measure.frame(n,'base'),n)
    assert r['effective']['trace']['lazy_lookahead']==False and r['effective']['trace']['sampling_window_voxels']==64
    names={'_'.join(map(str,k))+'.msgpack.zst' for k in KEYS}
    assert set(r['pages'])==set(r['by_tile'])==names and all(measure.hs(h) for h in r['pages'].values())
    assert set(r['opened'])<=set(files) and all(v and set(v)<={'fiber_trace','volume'} for v in r['opened'].values())
    assert all(any(q.startswith(t) for q in r['opened']) for t in ('original/sd2/2/0/','ct.zarr/2/'))
    s=r['summary']
    assert s['workers']==n and s['active_fiber_limit']==10*n and 0<s['peak_active_fibers']<=10*n
    assert s['complete'] and s['total_tiles']==s['finished_tiles']==8 and not s['active_fibers']
    assert s['started_pairs']==s['finished_pairs']>0 and s['reverse_checks']>0
    assert r['elapsed']>=s['wall_seconds']>0 and s['cpu_seconds']>0
    assert s['pieces']==r['pieces']==sum(r['by_tile'].values())>0 and r['points']>=48*r['pieces']
    assert math.isclose(r['length'],s['kept_base'],rel_tol=1.e-7)
def check(d):
    assert d['pins']==stamps() and d['build']==read(cc.D/'bridge.json')['build']
    assert d['build']['pins']==cc.pin() and d['build']['source']==cc.TRACE
    assert d['complete'] and len(d['rows'])==8
    files=measure.manifest()
    assert len({r['summary']['seed_candidates'] for r in d['rows']})==1
    for i,r in enumerate(d['rows']):checkrow(r,i,d['build'],files)
    res={}
    for n in (8,2):
        vv={}
        q=[r for r in d['rows'] if r['threads']==n]
        assert len({r['identity'] for r in q})==1
        for k in (A,B):
            a=[dict(measure.timing(r),peak=r['summary']['peak_active_fibers']) for r in q if r['method']==k]
            vv[k]={j:[t[j] for t in a] for j in a[0]}
        out={}
        for j in measure.METRICS:
            x,y=vv[A][j],vv[B][j]
            out[j]=dict(original=fmean(x),extended=fmean(y),ratio=fmean(x)/fmean(y),pairs=[u/v for u,v in zip(x,y)])
        res[str(n)]=dict(timing=out,data=vv)
    return res
def go():
    assert not DATA.exists()
    files=launch.valid()
    mods,dirs=cc.load_modules()
    root=HERE/('test-'+str(time.time_ns()))
    root.mkdir()
    d=dict(pins=stamps(),build=mods,group=root.name,complete=False,rows=[])
    script=cc.ENTRY/'pinned/volume-cartographer/scripts/run_fiber_stream_volume.py'
    for i,(n,k) in enumerate(ORDER):
        cfg=effective(launch.config('two','base'),n)
        job=root/('job-%02d'%i);job.mkdir()
        out=job/'out'
        f=job/'config.json'
        rp.write(f,cfg)
        env={**os.environ,'VC_BUILD_DIR':str(dirs[k])}
        print('start',i,n,k,flush=True)
        start=time.monotonic()
        with (job/'cli.log').open('xb') as log:
            subprocess.run([sys.executable,'-B',script,f,out],stdout=log,env=env,cwd=job,check=True,timeout=2100)
        dt=time.monotonic()-start
        row=dict(part=job.name,method=k,threads=n,modules=mods['modules'][k],elapsed=dt,
                 opened=launch.fetch_logs(job,files),**launch.readback(out,cfg))
        checkrow(row,i,mods,files)
        d['rows'].append(row)
        rp.write(root/'partial.json',d)
        print('finish',i,round(dt,2),row['pieces'],row['points'],row['summary']['peak_active_fibers'],flush=True)
    d['complete']=True
    d['result']=check(d)
    rp.write(DATA,d)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['run'],['check'])
    if sys.argv[1]=='run':go()
    d=read(DATA)
    assert d['result']==check(d)
    for n,v in d['result'].items():print(n,v['timing']['command'],v['timing']['cpu'])
