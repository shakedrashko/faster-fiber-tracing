"""Measure the extended and upstream modules on a single fixed concurrent capped configuration."""
from bridge import *
import launch
import measure
from statistics import fmean
import math
ORDER=('reference','candidate','candidate','reference')
OUT=D/'connected.json'
def pins():
    return {f.name:sha(f) for f in (D/'connected.py',D/'CONNECTED.md',D/'bridge.json',launch.D/'launch.py',
        launch.D/'linkcheck.py',launch.D/'guard.json',launch.D/'measure.py',D/'bridge.py')}
def load_modules():
    dirs={'reference':ROOT/'block/modules/reference','candidate':DEST}
    mods=read(DEST/'build.json')
    assert mods['pins']==pin() and mods['modules']==cli.validate(ENTRY/'pinned',ENTRY/'source.json',dirs)
    assert mods==read(D/'bridge.json')['build']
    return mods,dirs
def verify(doc):
    assert doc['pins']==pins() and doc['build']==read(D/'bridge.json')['build']
    assert doc['complete'] and len(doc['rows'])==4
    assert doc['build']['pins']==pin() and doc['build']['source']==TRACE
    files=measure.manifest()
    ref=doc['rows'][0]['identity']
    stats=[]
    names={'_'.join(map(str,k))+'.msgpack.zst' for k in measure.KEYS}
    for i,r in enumerate(doc['rows']):
        assert r['part']=='job-%02d'%i and r['method']==ORDER[i] and r['probe']
        assert r['modules']==doc['build']['modules'][ORDER[i]]
        assert r['effective']==measure.frame(2,'limited') and r['identity']==ref and measure.hs(ref)
        assert names==set(r['pages'])==set(r['by_tile']) and all(measure.hs(a) for a in r['pages'].values())
        assert set(r['opened'])<=set(files) and all(v and set(v)<={'fiber_trace','volume'} for v in r['opened'].values())
        assert all(any(k.startswith(t) for k in r['opened']) for t in ('original/sd2/2/0/','ct.zarr/2/'))
        s=r['summary']
        assert s['workers']==2 and s['peak_active_fibers']==s['active_fiber_limit']==20 and not s['active_fibers']
        assert s['complete'] and s['total_tiles']==s['finished_tiles']==8 and s['started_pairs']==s['finished_pairs']>0
        assert r['elapsed']>=s['wall_seconds']>0 and s['cpu_seconds']>0 and s['reverse_checks']>0
        assert s['pieces']==r['pieces']==sum(r['by_tile'].values()) and r['points']>=48*r['pieces'] and r['crossing']>0
        assert math.isclose(r['length'],s['kept_base'],rel_tol=1.e-7)
        stats.append(measure.timing(r))
    timed={}
    for metric in measure.METRICS:
        a,b,c,d=[t[metric] for t in stats]
        orig=fmean([a,d]);opt=fmean([b,c])
        timed[metric]=dict(reference=orig,extended=opt,ratio=orig/opt,saved=1-opt/orig,orders=[a/b,d/c])
    z=timed['command']
    return dict(jobs=stats,times=timed,timing_gate=min(z['orders'])>1 and z['saved']>=.15)
def execute():
    assert not OUT.exists()
    files=launch.valid()
    mods,dirs=load_modules()
    group='capped-'+sha(P(__file__))[:10]
    base=launch.D/group
    base.mkdir()
    doc=dict(build=mods,pins=pins(),group=group,rows=[],complete=False)
    c=launch.config('two','limited')
    script=ENTRY/'pinned/volume-cartographer/scripts/run_fiber_stream_volume.py'
    for i,key in enumerate(ORDER):
        name='job-%02d'%i
        case=base/name
        case.mkdir()
        out=case/'out'
        f=case/'config.json'
        rp.write(f,c)
        env={**os.environ,'VC_BUILD_DIR':str(dirs[key])}
        start=time.monotonic()
        with (case/'cli.log').open('xb') as o:
            subprocess.run([sys.executable,'-B',script,f,out],stdout=o,env=env,cwd=case,check=True,timeout=3600)
        dt=time.monotonic()-start
        opened=launch.fetch_logs(case,files)
        row=dict(part=name,method=key,probe=True,elapsed=dt,modules=mods['modules'][key],opened=opened,**launch.readback(out,c))
        doc['rows'].append(row)
        rp.write(base/'partial.json',doc)
        print(i,key,round(dt,3),row['pieces'],row['points'],len(opened),flush=True)
    doc['complete']=True
    doc['result']=verify(doc)
    rp.write(OUT,doc)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['run'],['check'])
    if sys.argv[1]=='run':execute()
    doc=read(OUT)
    assert doc['result']==verify(doc)
    print(doc['result']['times']['command'])
