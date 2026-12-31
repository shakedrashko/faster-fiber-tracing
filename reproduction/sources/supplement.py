"""Extend a frozen input list only in response to failed data requests logged by the tracer."""
from transfer import *
import manifests as lib
import argparse
def issued(path):
    prefix='transfer-'+sha(path)[:12]+'-'+sha(D/'transfer.py')[:10]
    lists=sorted((D/'access').glob(prefix+'-???.json'))
    recheck=D/'access'/('rechecked-'+sha(path)[:12]+'.json')
    if recheck.is_file() and not lists:return recheck
    assert lists
    return lists[-1]
def check(d,path):
    fields,cases=edition(path)
    require(d['file']==path.name and d['pins']==identity(path) and d['code']==integrity(),'source')
    allcases=[(name,m,k) for j,name in enumerate(sorted(cases)) for m,k in order(j,'transfer')]
    if d['action']=='transfer':
        schedule=allcases[:len(d['rows'])]
        require(len(schedule)==len(d['rows']),'schedule size')
    else:
        require(d['action']=='reprobe','protocol')
        marks=read(D/d['keys'])['probe']
        schedule=[(a,b,-1) for a,b in sorted(marks)]
    assert len(d['rows'])==len(schedule)
    extra={};probes=[]
    for i,(row,what) in enumerate(zip(d['rows'],schedule)):
        name,m,k=what
        require((row['site'],row['method'],row['cycle'])==what and row['part']=='case-%03d'%i,'wrong row')
        scan,zone,c=cases[name]
        inventory=fields['scrolls'][scan]
        lost=validate(row,inventory,c)
        if lost:
            probes.append([name,m])
            for key in lost:
                assert key not in inventory['files'] and [key,0] in row['opened']
                side=512 if key.startswith('ct.zarr/') else 256
                assert max(abs(j*side+side/2-u) for j,u in zip(map(int,key.split('/')[-3:]),c[::-1]))<=1250
                extra.setdefault(scan,set()).add(key)
    return {s:sorted(v) for s,v in sorted(extra.items())},sorted(probes)
def download(fields,ask,install):
    total=0
    for s,keys in ask.items():
        info=fields['scrolls'][s]
        for k in keys:
            src,part=k.split('/',1)
            url=info['sources'][src]+part
            f=lib.CACHE/'extension'/s/k
            b=lib.fetch(url,f,2**21)
            assert b and (len(b)==2**21 if src=='ct.zarr' else len(b)<=2**21)
            row=dict(status=200,**lib.describe(b))
            assert k not in info['files']
            print('found',s,k,row['bytes'],flush=True)
            total+=len(b)
            if install:
                dst=lib.CACHE/s/k
                dst.parent.mkdir(parents=True,exist_ok=True)
                if not dst.is_file():
                    with dst.open('xb') as new:new.write(b)
                assert sha(dst)==row['sha256']
                info['files'][k]=row
    return total
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('n',type=int)
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--extend',action='store_true')
    a=parser.parse_args()
    assert 1<=a.n<=30
    prior=D/('inputs-extended.json' if a.n==1 else 'inputs-scan%d.json'%(a.n-1))
    source=issued(prior)
    d=read(source)
    ask,checks=check(d,prior)
    print(prior.name,source.name,len(d['rows']),checks,flush=True)
    if not ask:
        require(d['action']=='reprobe' and d['complete'],'nothing to add')
        print('All requested blocks present on replay.')
        return
    fields=read(prior)
    assert 0<sum(len(v) for v in ask.values())<=60
    if not (a.fetch or a.extend):return
    if a.extend:
        require(len(d['rows'])==180 if d['action']=='transfer' else d['complete'],'need the entire failed schedule')
    n=download(fields,ask,a.extend)
    if a.extend:
        record=dict(before=sha(prior),source=sha(source),keys=ask,probe=checks,added=n)
        file=D/('gaps-%d.json'%a.n)
        lib.save(file,record)
        for p in (prior,file,D/'CHECKS.md',D/'supplement.py',D/'reprobe.py'):
            fields['stamp'][p.name]=sha(p)
        new=D/('inputs-scan%d.json'%a.n)
        lib.save(new,fields)
        inputs(new)
        print(new.name,sha(new),sum(len(u['files']) for u in fields['scrolls'].values()),sum(q['bytes'] for u in fields['scrolls'].values() for q in u['files'].values()))
if __name__=='__main__':
    assert __debug__
    main()
