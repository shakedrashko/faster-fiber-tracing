"""Paired comparison of alternative settings on an existing long run."""
import sys,re,types,time,os,json,hashlib,statistics
from pathlib import Path as P
D=P(__file__).resolve().parent
BASE=D.parent/'sheet-normal'
if not BASE.is_dir():BASE=D.parent/'sheetnormal'
sys.path.insert(0,str(BASE))
import verify as v
from verify import rp,read,require,sha,sig,integrity
METHODS={'lazy24':('reference','mini-lazy'),'bounded':('candidate','main'),
         'uncapped':('reference','uncapped'),'narrow':('candidate','mini'),
         'lazy32':('reference','lazy')}
INPUT='extra-0.json'
def files():
    return list(rp.declare('long'))
def extra(path):
    support=read(D/path)
    require(len(support)<=200,'halo')
    pref={'original':read(rp.HERE/'cases.json')['url']+'/','ct.zarr':read(rp.HERE/'ct-files.json')['source']}
    for k,q in support.items():
        require(re.fullmatch(r'(?:original/sd2/2/0|ct[.]zarr/2)/\d+/\d+/\d+',k),'key')
        name,rel=k.split('/',1)
        require(0<q['bytes']<=2**21 and re.fullmatch('[0-9a-f]{64}',q['sha256']),'hash or size')
        u=pref[name]+rel
        require(u.startswith('https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHercParis4/'),'origin')
        yield P(k),u,q
def allowed(ext):
    return {p.as_posix() for p,_,_ in files()+list(extra(ext)) if not p.name.startswith('.')}
def stamps(ext):
    return {p.name:sha(p) for p in [P(__file__),D/'PROTOCOL.md',D/ext,BASE/'verify.py']}
def plan():
    for i in (-1,0,1):
        for key in (reversed(METHODS) if i==1 else METHODS):yield key,i
def baseline(prior):
    old=read(prior)
    v.experiment(old)
    require(old['profile']=='long' and old['sites']==['east'],'baseline')
    bins={(r['version'],r['probe']):r['binary'] for r in old['rows']}
    ref=next(r for r in old['rows'] if r['version']=='reference' and not r['probe'])
    return bins,ref
def review(d,prior,folder=None):
    bins,ref=baseline(prior)
    ext=d['manifest']
    require(re.fullmatch('extra-[0-9]+[.]json',ext),'filename')
    require(d['complete'] and d['standard']==sha(prior) and d['code']==integrity() and d['inputs']==stamps(ext),'provenance')
    seen={};results={}
    require(len(d['rows'])==len(list(plan())),'trials')
    for j,(row,(m,t)) in enumerate(zip(d['rows'],plan())):
        ver,mode=METHODS[m]
        v.checkrow(row,j,'long','east',allowed(ext),folder)
        require(row['workers']==1 and (row['trial'],row['cycle'],row['version'],row['mode'],row['probe'])==(m,t,ver,mode,t<0),'schedule')
        require(row['binary']==bins[ver,t<0] and sig(row)==seen.setdefault(m,sig(row)),'binary or mismatch on repeat')
        if m=='bounded':require(sig(row)==sig(ref),'baseline equality')
        if t<0:
            results[m]=dict(same_page=row['pages']==ref['pages'],equal=sig(row)==sig(ref),opened=len(row['opened']),
                        records=row['read']['records'],points=row['read']['vertices'])
        else:
            for k,r in [('wall',row['summary']['wall_seconds']),('cpu',row['summary']['cpu_seconds']),('process',row['elapsed'])]:
                results[m][k]=results[m].get(k,0)+r*.5
    return results
def audit(row):
    out={}
    for s in (row/'input-keys.tsv').read_text().splitlines():
        k,vv=s.split('\t')
        require(vv in ('1','0') and k not in out and re.fullmatch(r'(?:original/sd2/2/0|ct[.]zarr/2)/\d+/\d+/\d+',k),'unknown')
        out[k]=int(vv)
    return out
def run(work,prior,ext):
    bins,ref=baseline(prior)
    require(work.is_absolute() and prior.is_absolute(),'absolute paths')
    original=work/'inputs-long'
    rp.inputs(original,'long')
    q=list(extra(ext))
    root=original if not q else work/('long-'+sha(D/ext)[:14])
    if q:
        for p,_,r in files()+[(P('start.json'),'',{'sha256':sha(rp.HERE/'extended.json')})]:
            f=root/p
            f.parent.mkdir(parents=True,exist_ok=True)
            if not f.exists():os.link(original/p,f)
            require(f.resolve()==f and sha(f)==r['sha256'],'base')
        for p,_,r in q:require((root/p).resolve()==root/p and sha(root/p)==r['sha256'],'extra')
    keys=allowed(ext)
    require(keys=={x.relative_to(root).as_posix() for k in ['ct.zarr','original'] for x in (root/k).rglob('*') if x.is_file() and not x.name.startswith('.')},'manifest')
    dest=work/('long-controls-'+str(time.time_ns()))
    dest.mkdir(exist_ok=False)
    report=dest/'observed.json'
    d=dict(complete=False,base=prior.parent.name+'.json' if prior.name=='observations.json' else prior.name,manifest=ext,
           standard=sha(prior),inputs=stamps(ext),code=integrity(),rows=[],gaps={})
    print(dest,flush=True)
    for j,(m,t) in enumerate(plan()):
        if t>=0 and d['gaps']:raise RuntimeError('Audit gaps. Repeat with a supplemental input.')
        a=types.SimpleNamespace(profile='long')
        part='case-%03d'%j
        ver,mode=METHODS[m]
        try:
            row=rp.call(a,work/'release',root,dest/part,keys,'east',ver,mode,probe=t<0)
        except RuntimeError as err:
            if t>=0 or 'missing, duplicated or unverified input' not in str(err):raise
            probe=audit(dest/part)
            bad=[k for k,x in sorted(probe.items()) if x==0]
            assert bad and all(k not in keys for k in bad) and all(k in keys or x==0 for k,x in probe.items())
            d['gaps'][m]=bad
            row=dict(opened=probe)
        d['rows'].append(dict(row,trial=m,cycle=t,part=part))
        rp.write(report,d)
    d['complete']=True
    print(json.dumps(review(d,prior,dest),indent=1),flush=True)
    rp.write(report,d)
if __name__=='__main__':
    assert __debug__
    if sys.argv[1]=='run':run(P(sys.argv[2]).resolve(),P(sys.argv[3]).resolve(),sys.argv[4] if len(sys.argv)>4 else INPUT)
    else:
        result=read(P(sys.argv[1]))
        print(json.dumps(review(result,BASE/'reports'/result['base']),indent=1))
