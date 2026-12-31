"""Validate saved block observations, inputs, methods, time ratios and round trips.
All results here are scoped to one connected seed box with a local cache.
"""
from inventory_guard import *
import argparse,statistics,math,re,json
ENTRY=D.parent/'entrypoint'
if not ENTRY.is_dir():ENTRY=BASE/'entrypoint'
TEMPLATE=rp.HERE/'paris4-trace.template.txt'
METHODS=('bounded','base','limited','uncapped')
METRICS=('command','tracing','cpu','per_pair_cpu','per_mm_cpu')
def wire(o):return json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(o):return hashlib.sha256(wire(o)).hexdigest()
def hs(x):return bool(re.fullmatch('[0-9a-f]{64}',x))
def frame(workers,mode):
    tpl=TEMPLATE.read_text(encoding='utf8')
    q=json.loads(tpl.replace('$'+'{TRACE_ACTIVE_FIBERS}',str(workers*10)).replace('$'+'{TRACE_WORKERS}',str(workers)))
    assert q.pop('cache_bytes')=='auto'
    q.update(prediction_manifest='original/.zattrs',source_identity='fixture:'+read(rp.HERE/'source.json')['manifest_sha256'],
           keys_xyz=KEYS,reverse_policy_version=1)
    q['stream'].update(ct_locator='ct.zarr',box_base_xyz=BOX)
    q['trace']['base_voxel_size_um']=None
    if mode=='uncapped':q['trace'].update(lazy_lookahead=True,lookahead_parent_cap=0)
    if mode=='limited':q['trace'].update(lazy_lookahead=True,sampling_window_voxels=24)
    return q
def manifest():
    a=read(TRACK)
    assert a['pins']==signed() and a['keys']==KEYS and a['box']==BOX
    data=a['objects']
    urls,prior=volume()
    assert set(data)==set(urls)
    for hist in ('support.json','dense.json','tail.json'):
        assert all(data[k]==v for k,v in read(D/hist)['objects'].items())
    for k,v in data.items():
        assert hs(v['sha256']) and 0<v['bytes']<=2**21 and v['known']==(k in prior)
        if k in prior:
            u,z=prior[k]
            assert u==urls[k] and z['sha256']==v['sha256'] and z['bytes']==v['bytes']
        else:assert urls[k].startswith(S3)
    return data
def timing(r):
    s=r['summary']
    return dict(command=r['elapsed'],tracing=s['wall_seconds'],cpu=s['cpu_seconds'],
        per_pair_cpu=s['cpu_seconds']/s['finished_pairs'],per_mm_cpu=s['cpu_seconds']/(r['length']*.0024),
        pairs=s['finished_pairs'],pieces=r['pieces'],points=r['points'],mm=r['length']*.0024,crossing=r['crossing'],
        seeds=s['seed_candidates'],calls=len(r['opened']),reverse_checks=s['reverse_checks'])
def check(path,partial=False,raw=None):
    data=manifest()
    o=read(path)
    kind=o['profile']
    assert kind in ('two','one') and o['driver']==sha(D/'launch.py')
    workers=2 if kind=='two' else 1
    order=[(m,c) for c in (0,1) for m in (METHODS if c==0 else reversed(METHODS))] if workers==2 else [
            (m,0) for m in ('bounded','base','uncapped','limited')]
    assert 0<len(o['rows'])<=len(order) and (not o['complete'] or len(o['rows'])==len(order))
    if not partial:assert o['complete']
    paths=[TRACK,TEMPLATE,ENTRY/'compare_cli.py',ENTRY/'source.json']+[D/k for k in ('build.json','inventory_block.py',
        'inventory_dense.py','inventory_tail.py','linkcheck.py','PLAN.md','PAD.md','TAIL.md','inventory_guard.py','GUARD.md')]
    assert o['pins']=={f.name:sha(f) for f in paths}
    b=read(D/'build.json')
    assert b['pins']=={f.name:sha(f) for f in (D/'inventory_block.py',D/'linkcheck.py',rp.HERE/'audit.cpp')}
    for kind0 in ('original','checked'):
        for flag in ('candidate','reference'):
            assert o['binaries'][kind0][flag]==dict(volume=b['library']['base'][kind0],fiber_trace=b['library'][flag][kind0])
    by={}
    uniq={}
    jobs=[]
    for j,r in enumerate(o['rows']):
        m,cy=order[j]
        assert (m,cy)==(r['method'],r['cycle']) and r['part']=='job-%02d'%j and r['probe'] is True
        names={'_'.join(map(str,k))+'.msgpack.zst' for k in KEYS}
        assert set(r['pages'])==names==set(r['by_tile']) and all(hs(s) for s in r['pages'].values())
        assert r['modules']==o['binaries']['checked']['candidate' if m=='bounded' else 'reference']
        assert r['effective']==frame(workers,m) and hs(r['identity'])
        k='base' if m=='bounded' else m
        assert uniq.setdefault(k,r['identity'])==r['identity']
        assert set(r['opened'])<=set(data) and all(v and set(v)<={'fiber_trace','volume'} for v in r['opened'].values())
        assert all(any(k0.startswith(pre) for k0 in r['opened']) for pre in ('original/sd2/2/0/','ct.zarr/2/'))
        s=r['summary']
        assert s['active_fibers']==0 and s['peak_active_fibers']==s['active_fiber_limit']==10*workers and s['workers']==workers
        assert s['finished_tiles']==s['total_tiles']==8 and s['finished_pairs']==s['started_pairs']>0 and s['complete']
        assert 0<s['wall_seconds']<=r['elapsed'] and 0<s['cpu_seconds'] and 0<s['reverse_checks']
        assert s['pieces']==r['pieces']==sum(r['by_tile'].values()) and r['points']>=48*r['pieces']
        assert math.isclose(r['length'],s['kept_base'],rel_tol=1e-7) and 0<r['crossing']<=r['pieces']
        if raw is not None:
            folder=raw/r['part']
            assert set(p.name for p in folder.glob('*.msgpack.zst'))==names
            for name,h in r['pages'].items():assert sha(folder/name)==h
        v=timing(r)
        by.setdefault(m,[]).append(v)
        jobs.append(dict(part=r['part'],method=m,cycle=cy,**v))
    av={m:{k:statistics.fmean(a[k] for a in rows) for k in rows[0]} for m,rows in by.items()}
    ratios={m:{k:av[m][k]/av['bounded'][k] for k in METRICS} for m in by if m!='bounded'}
    paired={m:[{k:u[k]/v[k] for k in METRICS} for u,v in zip(rows,by['bounded'])] for m,rows in by.items() if m!='bounded'}
    return dict(profile=kind,pin=rp.PIN,observations=sha(path),input_objects=len(data),bytes=sum(v['bytes'] for v in data.values()),
          jobs=jobs,mean=av,ratios=ratios,by_order=paired,iterations=len(order),complete=o['complete'])
def imported(src,proof):
    o=read(src);q=read(proof)
    assert o['complete'] and q['complete'] and q['source']==sha(src)
    assert q['pin']==rp.PIN and q['script']==sha(D/'read_stage.py')
    assert q['locator']==read(rp.HERE/'ct-files.json')['source'].rstrip('/')
    assert len(o['rows'])==len(q['rows'])
    n=p=c=0
    for r,z in zip(o['rows'],q['rows']):
        assert z['key']==r['identity'] and z['frame']=='20260411134726' and z['job']==r['part']
        assert z['method']==r['method'] and z['cycle']==r['cycle']
        assert z['fibers']==r['pieces'] and z['points']==r['points'] and z['page_set']==digest(r['pages'])
        assert math.isclose(z['length'],r['length'],rel_tol=1e-9) and all(hs(z[k]) for k in ('records','run_sha','locator_copy_sha'))
        assert z['run_sha']!=z['locator_copy_sha'] and sum(z['crossings'].values())==r['crossing']
        n+=z['fibers'];p+=z['points'];c+=z['crossings']['internal']+z['crossings']['both']
    return dict(report=sha(proof),rows=len(q['rows']),records=n,vertices=p,internal_crossings=c)
def default_file(kind):
    return D/'reports'/(kind+'-'+sha(D/'launch.py')[:10]+'.json')
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--path',type=P)
    a.add_argument('--kind',choices=('one','two'),default='two')
    a.add_argument('--partial',action='store_true')
    a.add_argument('--json',action='store_true')
    a.add_argument('--pages',type=P)
    a.add_argument('--imported',type=P)
    a.add_argument('--out',type=P)
    args=a.parse_args()
    path=args.path or default_file(args.kind)
    v=check(path,args.partial,args.pages)
    if args.imported:v['imported']=imported(path,args.imported)
    if args.out:rp.write(args.out,v)
    if args.json:print(json.dumps(v,allow_nan=False,sort_keys=True))
    else:
        for m,x in v['mean'].items():
            print(m,'command/stream/cpu/records/vertices',*[round(x[k],3) for k in ('command','tracing','cpu','pieces','points')])
        print('control / bounded, overall ratios', {k:round(r['command'],4) for k,r in v['ratios'].items()})
        if 'imported' in v:print(v['imported'])
if __name__=='__main__':
    assert __debug__
    main()
