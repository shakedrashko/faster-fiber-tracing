"""Test the native stream across neighboring ownership tiles and multiple workers."""
import os,sys,json,subprocess,time,re,math,statistics,copy
from pathlib import Path as P
from verify import ROOT,require,read,sha,rp,integrity,sig,box
SITES=('east','west','north','south')
MODES={'base':('reference',1,0),'patch':('candidate',1,0),'base2':('reference',2,0),
       'patch2':('candidate',2,0),'ordered2':('candidate',2,1)}
def plan(site,rounds):
    j=SITES.index(site)
    yield from ((m,True,-1) for m in ('patch','base','patch2','base2'))
    for cycle in range(rounds):
        pos=(j+cycle//2)%len(MODES)
        keys=list(MODES)
        keys=keys[pos:]+keys[:pos]
        for m in keys if (cycle+j)%2==0 else reversed(keys):
            yield m,False,cycle
def inventory():
    return {p.name:sha(p) for p in [P(__file__),ROOT/'REPETITIONS.md',ROOT/'verify.py',ROOT/'code/checks.json']}
def tiles(site):
    ctr=rp.read(rp.HERE/'cases.json')['sites'][site]['center_xyz']
    return [[n//64-((t>>j)&1) for j,n in enumerate(ctr)] for t in range(8)]
def run(work,sites,slots):
    rounds=6
    inputs=work/'inputs-small'
    keys={k.as_posix():v for k,_,v in rp.declare('small')}
    files={f.relative_to(inputs).as_posix() for d in ('original','ct.zarr') for f in (inputs/d).rglob('*') if f.is_file()}
    require(files==set(keys),'fixture files')
    for k,a in keys.items():
        require((inputs/k).stat().st_size==a['bytes'] and sha(inputs/k)==a['sha256'],k)
    require(sites and len(set(sites))==len(sites) and set(sites)<=set(SITES) and slots in (1,2),'plan')
    dest=work/('neighbors-'+str(slots)+'-'+str(time.time_ns()))
    dest.mkdir()
    record=dict(source=inventory(),code=integrity(),complete=False,sites=sites,rounds=rounds,slots=slots,rows=[])
    print(dest.name,flush=True)
    for s in sites:
        for mode,probe,cycle in plan(s,rounds):
            v,w,ordered=MODES[mode]
            part='trial-%03d'%len(record['rows'])
            binary=work/'release'/('small_'+v+'_'+('probe' if probe else 'policy' if ordered else 'plain'))
            out=dest/part
            cmd=[binary,'volume',s,64,240,8,out,'main',8,1,w,ordered,slots]
            env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','GLIBC_TUNABLES':'glibc.malloc.tcache_count=65535'}
            start=time.monotonic()
            subprocess.run(list(map(str,cmd)),cwd=inputs,env=env,timeout=7200,check=True,stdout=subprocess.DEVNULL)
            sec=time.monotonic()-start
            row=dict(site=s,mode=mode,cycle=cycle,slots=slots,probe=probe,part=part,binary=sha(binary),elapsed=sec,
                     summary=read(out/'summary.json'),read=read(out/'checked.json'),
                     pages={p.name:sha(p) for p in (out/'tiles').glob('*.msgpack.zst')})
            require(P(row['read']['config'].pop('ct_locator'))==inputs/'ct.zarr','CT root')
            if probe:
                observed={}
                for line in (out/'input-keys.tsv').read_text().splitlines():
                    k,status=line.split('\t')
                    require(k not in observed,'duplicate input')
                    observed[k]=int(status)
                row['observed']=observed
            record['rows'].append(row)
            rp.write(dest/'groups.json',record)
            validate(row,keys)
            print(part,s,mode,cycle,row['read']['vertices'],round(row['summary']['wall_seconds'],2),flush=True)
    record['complete']=True
    rp.write(dest/'groups.json',record)
    review(record)
    print(dest/'groups.json',flush=True)
def validate(row,keys):
    s,m,probe=row['site'],row['mode'],row['probe']
    v,w,ordered=MODES[m]
    a,b=row['summary'],row['read']
    require(a['complete'] and a['started_pairs']==a['finished_pairs']>0 and a['finished_tiles']==a['total_tiles']==8,'completeness')
    require(b['records']==a['pieces'] and b['vertices']>=48*a['pieces'],'geometry')
    require(a['workers']==w and a['active_fiber_limit']==8,'worker count')
    require(b['sampling_window']==64 and not b['lazy'] and b['limit']==32,'beam')
    cfg=dict(box_base_xyz=box('small',s),ct_level=2,workers=w,active_fibers=8,seed_workers=1,max_open=row['slots'],
             admit_batch=16,reverse_consistency=True,policy_grid_base=8,decision_base=64,maximum_base=240)
    if ordered:cfg['ordered_workers']=True
    require(cfg==b['config'] and tiles(s)==b['tiles'],'config')
    require(sorted(row['pages'])==sorted('_'.join(map(str,t))+'.msgpack.zst' for t in tiles(s)),'tile keys')
    require(all(re.fullmatch(r'[a-f0-9]{64}',h) for h in [*row['pages'].values(),row['binary']]),'digest')
    require(all(math.isfinite(u) and u>0 for u in [a['wall_seconds'],a['cpu_seconds'],row['elapsed']]),'timing')
    if probe:
        obs=row['observed']
        require(all(h in keys and value==1 for h,value in obs.items()),'input gaps')
        require(any(h.startswith('ct.zarr/') for h in obs) and any(h.startswith('original/') for h in obs),'no CT or field')
    else:require('observed' not in row,'undocumented probe')
def review(data):
    require(data['complete'] and data['code']==integrity() and data['source']==inventory(),'source')
    sites=data['sites']
    require(sites and len(set(sites))==len(sites) and set(sites)<=set(SITES) and data['rounds']==6 and data['slots'] in (1,2),'design')
    trials=[(s,*v) for s in sites for v in plan(s,data['rounds'])]
    rows=data['rows']
    require(len(rows)==len(trials),'size')
    keys={k.as_posix() for k,_,v in rp.declare('small')}
    bins={}
    for j,(r,(s,m,a,c)) in enumerate(zip(rows,trials)):
        require((r['site'],r['mode'],r['probe'],r['cycle'],r['part'])==(s,m,a,c,'trial-%03d'%j),'trial')
        require(r['slots']==data['slots'],'open tiles')
        validate(r,keys)
        v,w,o=MODES[m]
        require(bins.setdefault((v,a,o),r['binary'])==r['binary'],'binary')
    require(len(set(bins.values()))==len(bins),'builds')
    ans={}
    for s in sites:
        pairs={m:[r for r in rows if r['site']==s and r['mode']==m and not r['probe']] for m in MODES}
        reference=pairs['base'][0]
        z=ans[s]=dict(pieces=reference['summary']['pieces'],vertices=reference['read']['vertices'],methods={})
        for m,group in pairs.items():
            require(len(group)==6,'cycle')
            probes=[r for r in rows if r['site']==s and r['mode']==m and r['probe']]
            require(len(probes)==int(m!='ordered2'),'probes')
            row=dict(same_pages=sum(r['pages']==reference['pages'] for r in group),
                same_all=sum(sig(r)==sig(reference) for r in group),
                pages_repeat=all(t['pages']==group[0]['pages'] for t in group),counts_repeat=all(sig(t)==sig(group[0]) for t in group),
                unique_pages=len({tuple(sorted(t['pages'].items())) for t in group}),
                unique_signatures=len({json.dumps(sig(t),sort_keys=True) for t in group}),
                same_probe=all(sig(r)==sig(reference) for r in probes) if probes else None,
                seconds={k:statistics.mean(r['summary'][k+'_seconds'] for r in group) for k in ('wall','cpu')})
            z['methods'][m]=row
    return ans
if __name__=='__main__':
    if sys.argv[1]=='run':run(P(sys.argv[2]).resolve(),list(SITES),int(sys.argv[3]))
    else:
        t=review(read(P(sys.argv[1])))
        if '--json' in sys.argv:print(json.dumps(t,sort_keys=True,indent=1))
        else:
            for m in MODES:
                r=[x['methods'][m] for x in t.values()]
                print(m,*(round(sum(d['seconds'][u] for d in r),3) for u in ('wall','cpu')),
                      *(sum(d[v] for d in r) for v in ('same_pages','same_all','pages_repeat','counts_repeat')))
