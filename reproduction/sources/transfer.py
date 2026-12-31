"""Measure identical local neighborhoods across six additional published volumes."""
import sys,os,json,time,subprocess,hashlib,statistics,re,math
from pathlib import Path as P
D=P(__file__).resolve().parent
if (D.parent/'sheet-normal/verify.py').is_file():BASE=D.parent/'sheet-normal'
else:BASE=D.parent/'sheetnormal'
sys.path.insert(0,str(BASE))
from verify import require,read,rp,sha,integrity,sig
METHODS={'base':('reference','main',64,False,32),'bounded':('candidate','main',64,False,32),
         'deferred':('cone','main',64,False,32),'uncapped':('reference','uncapped',64,True,0),
         'limited':('reference','mini-lazy',24,True,32)}
SHORT=['bounded','base','deferred','uncapped','limited']
def order(index,action):
    if action=='survey':
        yield 'bounded',-1
        return
    for k in SHORT:yield k,-1
    m=list(METHODS)
    cut=index%len(m)
    ring=m[cut:]+m[:cut]
    for cycle in (0,1):
        for k in ring if (index+cycle)%2==0 else reversed(ring):
            yield k,cycle
def tilekeys(c):
    return [[a//128-((bit>>j)&1) for j,a in enumerate(c)] for bit in range(8)]
def edition(path):
    fields=read(path)
    for k,v in fields['stamp'].items():require(sha(D/k)==v,k)
    frozen=read(D/'selection.json')
    for k,v in frozen['pins'].items():require(sha(D/k)==v,k)
    scans=read(D/'published.json')['scrolls']
    cases={}
    for item in frozen['regions']:
        s=item['scan'];zone=('low','middle')[item['slot']]
        c=item['site']['center_xyz']
        require(s in scans and s!='PHercParis4' and all(scans[s]['tests'].values()),'non-cohort')
        require(fields['scrolls'][s]['sources']==scans[s]['sources'],'scan identity')
        n=s+'-'+zone
        require(n not in cases and fields['scrolls'][s]['sites'][zone]==dict(center_xyz=c),'changed site')
        cases[n]=(s,zone,c)
    require(len(cases)==12 and len(fields['scrolls'])==6,'population')
    return fields,cases
def inputs(path):
    fields,cases=edition(path)
    for s,x in fields['scrolls'].items():
        folder=D/'scratch'/s
        for p in ['cases.json','ct-files.json']:require(read(folder/p)==dict(sites=x['sites']),'metadata')
        listed={k for k,d in x['files'].items() if d['status']==200}
        present={f.relative_to(folder).as_posix() for a in ['original','ct.zarr'] for f in (folder/a).rglob('*') if f.is_file()}
        require(listed==present,'unexpected staged files '+s)
        for k in sorted(present):
            f=folder/k
            d=x['files'][k]
            require(f.stat().st_size==d['bytes'] and sha(f)==d['sha256'],'digest '+s+'/'+k)
    return fields,cases
def executable(m,audit):
    v=METHODS[m][0]
    if v=='cone':return D.parent/'cone/build'/('small_TestCones' if audit else 'small_FiberTrace')
    return BASE/'work/release'/('small_'+v+'_'+('probe' if audit else 'plain'))
def identity(path):
    return {f.name:sha(f) for f in [P(__file__),D/'TRANSFER.md',D/'selection.json',path,BASE/'verify.py',BASE/'code/checks.json',D/'cone-build.json']}
def validate(r,info,c,folder=None):
    a=r['summary'];b=r['read']
    v,m,win,lazy,cap=METHODS[r['method']]
    require(a['complete'] and a['finished_pairs']==a['started_pairs'] and a['finished_tiles']==a['total_tiles']==8,'unfinished')
    require(b['vertices']>=48*b['records'] and b['records']==a['pieces'] and a['workers']==1,'readback')
    require(a['active_fiber_limit']==8 and b['tiles']==tilekeys(c),'seeds')
    require((b['sampling_window'],b['lazy'],b['limit'])==(win,lazy,cap),'policy')
    cfg=dict(box_base_xyz=[[u+i for u in c] for i in (-384,384)],ct_level=2,workers=1,active_fibers=8,seed_workers=1,max_open=1,
             admit_batch=16,reverse_consistency=True,policy_grid_base=8,decision_base=64,maximum_base=240)
    require(b['config']==cfg,'configuration')
    require(sorted(r['pages'])==sorted('_'.join(map(str,t))+'.msgpack.zst' for t in tilekeys(c)),'page coverage')
    for h in [r['binary'],*r['pages'].values()]:require(re.fullmatch('[0-9a-f]{64}',h),'hash')
    require(all(math.isfinite(q) and q>0 for q in [a['cpu_seconds'],a['wall_seconds'],r['elapsed']]),'time')
    if folder:
        require(sha(executable(r['method'],r['cycle']<0))==r['binary'],'binary drift')
        require(read(folder/'summary.json')==a,'counters')
        for k,h in r['pages'].items():require(sha(folder/'tiles'/k)==h,'page digest')
    missed=[]
    if r['cycle']<0:
        keys=r['opened']
        require(len(keys)==len(set(k for k,status in keys)) and keys==sorted(keys),'keys')
        for k,status in keys:
            require(re.fullmatch(r'(?:original/sd2/2/0|ct[.]zarr/2)/\d+/\d+/\d+',k) and status in (0,1),'path')
            item=info['files'].get(k)
            if not item or item['status']!=200 or status!=1:missed.append(k)
        if not missed and a['started_pairs']:
            require(any(k.startswith('original/') for k,y in keys) and any(k.startswith('ct.zarr/') for k,y in keys),'empty channel')
    else:require('opened' not in r and 'proof' not in r,'probe leakage')
    return missed
def compare(d,path,root=None):
    records,cases=edition(path)
    require(d['pins']==identity(path) and d['code']==integrity() and d['complete'],'pin mismatch')
    table={}
    i=0
    binaries={}
    allmiss={}
    for j,(key,(s,zone,c)) in enumerate(sorted(cases.items())):
        site=table[key]={}
        warm={}
        rows={m:[] for m in METHODS}
        for m,cycle in order(j,d['action']):
            r=d['rows'][i]
            require(r['part']=='case-%03d'%i and (r['site'],r['method'],r['cycle'])==(key,m,cycle),'schedule')
            i+=1
            missed=validate(r,records['scrolls'][s],c,root/r['part'] if root else None)
            require(binaries.setdefault((m,cycle<0),r['binary'])==r['binary'],'changed executable')
            if missed:allmiss.setdefault(s,set()).update(missed)
            if d['action']=='survey':continue
            if cycle<0:
                warm[m]=r
            else:
                require(sig(r)==sig(warm[m]),'nonrepeatable '+key+' '+m)
                rows[m].append(r)
        if d['action']=='survey':continue
        for m,pair in rows.items():
            require(len(pair)==2,'incomplete pair')
            a=warm[m]
            eq=sig(a)==sig(warm['base'])
            site[m]=dict(pages=a['pages']==warm['base']['pages'],equal=eq,pairs=a['summary']['finished_pairs'],
                  files=len(a['opened']),vertices=a['read']['vertices'],records=a['read']['records'],
                  wall=statistics.mean(t['summary']['wall_seconds'] for t in pair),
                  cpu=statistics.mean(t['summary']['cpu_seconds'] for t in pair),
                  process=statistics.mean(t['elapsed'] for t in pair))
    require(len(d['rows'])==i,'unaccounted trial')
    if d['action']=='survey':return {s:sorted(v) for s,v in allmiss.items()}
    require(d['action']=='transfer' and not allmiss,'unresolved data requests')
    total={m:{v:sum(r[m][v] for r in table.values()) for v in next(iter(table.values()))[m]} for m in METHODS}
    for m in METHODS:
        for u in ('cpu','wall'):
            ratios=[sum(r[m][u] for k,r in table.items() if k.startswith(s+'-'))/sum(r['base'][u] for k,r in table.items() if k.startswith(s+'-')) for s in sorted(records['scrolls'])]
            total[m]['mean_fraction_'+u]=statistics.mean(ratios)
            total[m]['faster_scrolls_'+u]=sum(x<1 for x in ratios)
    return dict(sites=table,totals=total)
def one(dest,j,zone,k,mode,cycle,scan,info,c):
    part='case-%03d'%j
    exe=executable(mode,cycle<0)
    folder=D/'scratch'/scan
    out=dest/part
    env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','GLIBC_TUNABLES':'glibc.malloc.tcache_count=65535'}
    cmd=[exe,'volume',zone,128,240,8,out,METHODS[mode][1],8,1,1,0,1]
    tick=time.monotonic()
    p=subprocess.run(list(map(str,cmd)),cwd=folder,env=env,timeout=14400,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True)
    elapsed=time.monotonic()-tick
    if p.returncode:print(p.stderr[-640:],flush=True);p.check_returncode()
    r=dict(site=k,method=mode,cycle=cycle,part=part,elapsed=elapsed,binary=sha(exe),
          summary=read(out/'summary.json'),read=read(out/'checked.json'),pages={f.name:sha(f) for f in (out/'tiles').glob('*.msgpack.zst')})
    require(P(r['read']['config'].pop('ct_locator'))==folder/'ct.zarr','CT locator')
    if cycle<0:
        r['opened']=sorted([[k,int(v)] for k,v in [line.split('\t') for line in (out/'input-keys.tsv').read_text().splitlines()]])
        if mode=='deferred':
            proof=re.findall(r'cone-checked (\d+) (\d+) (\d+) (\d+)',p.stderr)
            if proof:r['proof']=list(map(int,proof[0]))
    missed=validate(r,info,c,out)
    print(k,mode,cycle,r['summary']['finished_pairs'],r['read']['vertices'],round(r['elapsed'],3),len(missed),flush=True)
    return r
def run(action,path):
    assert action in ('survey','transfer')
    records,cases=inputs(path)
    h=identity(path)
    dest=D/(action+'-'+h[path.name][:12]+'-'+h[P(__file__).name][:10])
    dest.mkdir(exist_ok=True)
    src=dest/'measure.json'
    print(src,flush=True)
    d=dict(action=action,complete=False,file=path.name,code=integrity(),pins=h,rows=[])
    if src.exists():
        prev=read(src)
        require((prev['action'],prev['code'],prev['pins'])==(action,d['code'],h),'resume')
        d=prev
    i=0
    for j,(k,(s,zone,c)) in enumerate(sorted(cases.items())):
        for mode,cycle in order(j,action):
            info=records['scrolls'][s]
            if i==len(d['rows']):
                item=one(dest,i,zone,k,mode,cycle,s,info,c)
                d['rows'].append(item)
                rp.write(src,d)
            else:
                item=d['rows'][i]
                require((item['site'],item['method'],item['cycle'])==(k,mode,cycle),'order')
                validate(item,info,c,dest/item['part'])
            i+=1
    d['complete']=True
    final=compare(d,path,dest)
    rp.write(src,d)
    rp.write(dest/'review.json',final)
    print(final.get('totals',final),flush=True)
if __name__=='__main__':
    assert __debug__
    if sys.argv[1] in ('survey','transfer'):
        run(sys.argv[1],D/sys.argv[2])
    else:
        p=P(sys.argv[1]);x=read(p)
        print(json.dumps(compare(x,D/x['file']),sort_keys=True,indent=1))
