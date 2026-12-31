"""Supplemental alternatives for the two larger Paris 4 tiles.
Replay starts from the existing exact script and an already verified standard run.
"""
import sys,time,statistics,json,types
from pathlib import Path as P
import verify as v
from verify import require,read,sha,rp,integrity,sig,ROOT
METHODS={'bounded':('candidate','main'),'uncapped':('reference','uncapped'),
         'lazy32':('reference','lazy'),'cap64':('reference','cap64'),
         'mini-lazy':('reference','mini-lazy'),'mini':('candidate','mini')}
def plan():
    for j,site in enumerate(('east','north')):
        keys=list(METHODS)
        if j:keys=keys[3:]+keys[:3]
        for name in keys:yield site,name,-1
        for cycle in (0,1):
            order=keys if (j+cycle)%2==0 else keys[::-1]
            for name in order:yield site,name,cycle
def inputs():
    return {f.name:sha(f) for f in (P(__file__),ROOT/'CONTROL.md',ROOT/'verify.py')}
def allowed():
    return {k.as_posix() for k,_,_ in rp.declare('short') if not k.name.startswith('.')}
def review(d,prior,folder=None):
    require(d['complete'] and d['input']==inputs() and d['code']==integrity(),'inputs')
    require(sha(prior)==d['standard'] and prior.parent.name+'.json'==d['base'] if prior.name=='observations.json'
            else sha(prior)==d['standard'] and prior.name==d['base'],'reference')
    study=read(prior)
    groups=v.experiment(study)
    require(study['profile']=='short' and sorted(study['sites'])==['east','north'],'sites')
    refs={x['site']:x for x in study['rows'] if x['version']=='reference' and x['workers']==1 and x['mode']=='main' and not x['probe']}
    bins={(x['version'],x['probe']):x['binary'] for x in study['rows'] if x['workers']==1}
    data=d['rows']
    require(len(data)==len(list(plan())),'length')
    keys=allowed()
    dest={}
    history={}
    for i,(row,(s,m,j)) in enumerate(zip(data,plan())):
        v.checkrow(row,i,'short',s,keys,folder)
        ver,mode=METHODS[m]
        require((row['version'],row['mode'],row['trial'],row['cycle'],row['probe'],row['workers'])==(ver,mode,m,j,j<0,1),'schedule')
        require(bins[ver,j<0]==row['binary'],'executable')
        require(history.setdefault((s,m),sig(row))==sig(row),'variable outcome')
        if m=='bounded':require(sig(row)==sig(refs[s]),'reference mismatch')
        by=dest.setdefault(s,{})
        if j<0:
            by[m]=dict(page=row['pages']==refs[s]['pages'],equal=sig(row)==sig(refs[s]),
                       keys=len(row['opened']),pieces=row['summary']['pieces'],vertices=row['read']['vertices'])
        else:
            for label,num in [('wall',row['summary']['wall_seconds']),('cpu',row['summary']['cpu_seconds']),('process',row['elapsed'])]:
                by[m][label]=by[m].get(label,0.)+num*.5
    summary={}
    for m in METHODS:
        summary[m]={k:sum(x[m][k] for x in dest.values()) for k in ('page','equal','wall','cpu','process')}
    return dict(sites=dest,overall=summary)
def run(work,prior):
    assert prior.name=='observations.json' and prior.parent.parent==work
    a=types.SimpleNamespace(profile='short')
    fixture=work/'inputs-short'
    real=fixture/'wide'
    files={p.relative_to(real) for part in ('ct.zarr','original') for p in (real/part).rglob('*') if p.is_file()}
    taken=rp.declare('short')
    require({k for k,_,r in taken}==files and sha(real/'extended.json')==sha(rp.HERE/'extended.json'),'fixture')
    for k,_,r in taken:require(sha(real/k)==r['sha256'],'CT digest')
    v.experiment(read(prior))
    output=work/('controls-'+str(time.time_ns()))
    output.mkdir()
    d=dict(complete=False,input=inputs(),standard=sha(prior),base=prior.parent.name+'.json',code=integrity(),rows=[])
    report=output/'controls.json'
    print(report,flush=True)
    keys=allowed()
    for i,(site,name,cycle) in enumerate(plan()):
        part='case-%03d'%i
        ver,mode=METHODS[name]
        row=rp.call(a,work/'release',fixture,output/part,keys,site,ver,mode=mode,probe=cycle<0)
        d['rows'].append(dict(row,part=part,trial=name,cycle=cycle))
        rp.write(report,d)
    d['complete']=True
    out=review(d,prior,output)
    rp.write(report,d)
    print(out['overall'],flush=True)
if __name__=='__main__':
    assert __debug__
    if sys.argv[1]=='run':run(P(sys.argv[2]).resolve(),P(sys.argv[3]).resolve())
    else:
        d=read(P(sys.argv[1]))
        result=review(d,ROOT/'reports'/d['base'])
        print(json.dumps(result,indent=1,sort_keys=True))
