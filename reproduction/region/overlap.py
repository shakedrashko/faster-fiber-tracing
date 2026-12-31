"""Additional simultaneous pairs on swapped Linux CPU sets after the mixed sequential result."""
from run_region import *
MODE='limited'
CACHE_BYTES=512*1024**2
STORED=D/'overlap.json'
def stamps():
    return {p.name:sha(p) for p in (D/'limited.json',D/'OVERLAP.md',P(__file__),D/'run_region.py')}
def assess(q):
    old=read(D/'limited.json')
    assert q['source']==stamps() and q['build']==old['build'] and verify(old)==old['result']
    data=inventory(q['extra'])
    assert all(data[k]==v for k,v in old['extra'].items())
    assert len(q['rows'])==4 and len(set(q['cpu_ids']))==len(q['cpu_ids'])==4
    assert len(set(t['identity'] for t in q['rows']))==1
    stats=[]
    for i,row in enumerate(q['rows']):
        assert row['cpus']==q['cpu_ids'][2*(i%2):2*(i%2)+2]
        cfg=row['effective'].copy()
        assert cfg.pop('cache_bytes')==CACHE_BYTES
        check_row(dict(row,effective=cfg),i,MODE,q['build'],data)
        assert row['summary']['seed_candidates']==old['rows'][0]['summary']['seed_candidates']
        assert math.isclose(row['end']-row['begin'],row['elapsed']) and row['begin']>=0
        stats.append(m.timing(row))
    shifts=[];overlap=[]
    for a,b in zip(q['rows'][::2],q['rows'][1::2]):
        shifts.append(b['begin']-a['begin'])
        assert 0<=shifts[-1]<1
        overlap.append(min(a['end'],b['end'])-b['begin'])
        assert overlap[-1]>0
    comparisons={}
    for k in m.METRICS:
        a,b,c,d=[r[k] for r in stats]
        comparisons[k]=dict(upstream=(b+c)/2,extended=(a+d)/2,ratios=[b/a,c/d],saved=1-(a+d)/(b+c))
    return dict(jobs=stats,metrics=comparisons,concurrent_s=overlap,start_offset_s=shifts,
                faster_on_both=min(comparisons['command']['ratios'])>1)
def trial():
    assert not STORED.exists()
    extra=read(D/'extra.json') if (D/'extra.json').exists() else {}
    cache=inventory(extra)
    assert set(cache)=={p.relative_to(INPUT).as_posix() for p in INPUT.rglob('*') if p.is_file()}
    assert all(sha(INPUT/k)==r['sha256'] for k,r in cache.items())
    build,dirs=cc.load_modules()
    script=cc.ENTRY/'pinned/volume-cartographer/scripts/run_fiber_stream_volume.py'
    cfg=dict(build_config(MODE),cache_bytes=CACHE_BYTES)
    root=D/('overlap-'+str(time.time_ns()))
    root.mkdir()
    allowed=sorted(os.sched_getaffinity(0))
    assert len(allowed)>=4
    ids=allowed[:4]
    doc=dict(source=stamps(),build=build,extra=extra,cpu_ids=ids,rows=[])
    for start in (0,2):
        jobs=[]
        for i in range(start,start+2):
            tag=SEQ[i]
            dest=root/('job-%02d'%i)
            dest.mkdir()
            rp.write(dest/'config.json',cfg)
            jobs.append((tag,dest,ids[2*(i%2):2*(i%2)+2]))
        running=[]
        try:
            t0=time.monotonic()
            for tag,dest,cores in jobs:
                env={**os.environ,'VC_BUILD_DIR':str(dirs[tag])}
                os.sched_setaffinity(0,cores)
                assert sorted(os.sched_getaffinity(0))==cores
                with (dest/'cli.log').open('xb') as out:
                    begin=time.monotonic()-t0
                    child=subprocess.Popen([sys.executable,'-B',script,dest/'config.json',dest/'out'],
                                           cwd=dest,env=env,stdout=out)
                    running.append(dict(begin=begin,child=child))
                os.sched_setaffinity(0,allowed)
            for obj,(_,_,cores) in zip(running,jobs):
                assert sorted(os.sched_getaffinity(obj['child'].pid))==cores
            while any('end' not in d for d in running):
                for d in running:
                    if 'end' not in d:
                        state=d['child'].poll()
                        if state is not None:
                            d['end']=time.monotonic()-t0
                            assert state==0,state
                assert time.monotonic()-t0<14400
                time.sleep(.02)
        finally:
            os.sched_setaffinity(0,allowed)
            for obj in running:
                proc=obj['child']
                if proc.poll() is None:proc.terminate()
                proc.wait()
        for k,((tag,dest,cores),record) in enumerate(zip(jobs,running)):
            times={key:record[key] for key in ('begin','end')}
            progress=[]
            for line in (dest/'cli.log').read_text().splitlines():
                if not line.startswith('{'):continue
                q=json.loads(line)
                if 'active_fibers' in q and not q.get('complete',False):
                    progress.append([q[x] for x in ('wall_seconds','active_fibers','busy_workers','finished_tiles','finished_pairs')])
            row=dict(part=dest.name,method=tag,cycle=start//2,cpus=cores,probe=True,modules=build['modules'][tag],
                elapsed=times['end']-times['begin'],progress=progress,**times,opened=launch.fetch_logs(dest,cache),
                **launch.readback(dest/'out',cfg))
            doc['rows'].append(row)
            print(tag,cores,round(row['elapsed'],2),row['pieces'],row['points'],flush=True)
        rp.write(root/'partial.json',doc)
    doc['result']=assess(doc)
    rp.write(STORED,doc)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['check'],['run'])
    if sys.argv[1]=='run':trial()
    doc=read(STORED)
    assert assess(doc)==doc['result']
    print(doc['result']['metrics']['command'])
