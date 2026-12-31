"""Recompute paired transfer evidence from the complete observations. Standard library only."""
import argparse,copy,hashlib,itertools,json,math,statistics
from pathlib import Path as P
import repeat
from transfer import D,BASE,read,sha,require,rp,METHODS,sig,compare,edition,identity,inputs,order,tilekeys
PUBLIC=('base','uncapped','limited')
TIMES=('cpu','wall','process')
def selected():
    files=sorted((D/'reports').glob('transfer-*-measure.json'))
    require(len(files)==1,'expected exactly one primary measurement')
    return files[0]
def cases(d):
    path=D/repeat.MANIFEST
    require(d['file']==path.name and d['action']=='transfer','workload')
    _=list(repeat.files())
    require(len(_)==937,'input list')
    repeat.pin()
    review=compare(d,path)
    fields,sites=edition(path)
    binary={}
    marks={}
    for row in d['rows']:
        m=row['method'];key=row['site']
        version=METHODS[m][0]
        probe=row['cycle']==-1
        require(binary.setdefault((version,probe),row['binary'])==row['binary'],'executable changed')
        if probe:marks[key,m]=row
        else:require('proof' not in row and 'opened' not in row,'instrumentation leak')
    require(len(binary)==len(set(binary.values()))==6,'executable count')
    proof={}
    for k,(s,z,c) in sorted(sites.items()):
        base=marks[k,'base']
        for m in ['bounded','deferred']:
            require(sig(marks[k,m])==sig(base),'different result '+m+' '+k)
        q=marks[k,'deferred']
        # A volume with no deferred stages will not have a proof marker.
        a=q.get('proof',[0]*4)
        require(len(a)==4 and all(type(v)==int and v>=0 for v in a) and a[1]<=a[2] and a[3]<=8*a[0],'stage accounting')
        if a[0]:require(a[2]>=a[1]>0 and a[3]>0,'no checked winner')
        else:require(not any(a),'invalid empty stage')
        proof[k]=dict(zip(('stages','built','possible','checked'),a))
    return review,binary,proof,marks
def summarize(d):
    ref,bins,stages,marks=cases(d)
    totals=ref['totals']
    sites=ref['sites']
    orderby=sorted({s.rsplit('-',1)[0] for s in sites})
    require(len(orderby)==6 and len(sites)==12,'cohort')
    scans={}
    for s in orderby:
        ps=[k for k in sites if k.startswith(s+'-')]
        require(len(ps)==2,'sites')
        tab=scans[s]={}
        for m in METHODS:
            u=tab[m]={j:sum(sites[k][m][j] for k in ps) for j in TIMES+('records','vertices','pairs','equal','pages')}
            for j in TIMES:u[j+'_fraction']=u[j]/tab['base'][j]
            u['matched_tiles']=sum(sum(marks[k,m]['pages'][name]==h for name,h in marks[k,'base']['pages'].items()) for k in ps)
            u['repeats']={j:[sum(v['elapsed'] if j=='process' else v['summary'][j+'_seconds'] for v in d['rows']
                                  if v['cycle']==cy and v['method']==m and v['site'] in ps) for cy in [0,1]] for j in TIMES}
            for j in TIMES:require(math.isclose(statistics.mean(u['repeats'][j]),u[j],rel_tol=1.e-12),'timing check')
    members={}
    for m in METHODS:
        z=members[m]={}
        z['pages']=sum(tab[m]['matched_tiles'] for tab in scans.values())
        for k in TIMES:
            ratios=[tab[m][k+'_fraction'] for tab in scans.values()]
            z[k]=dict(ratio_of_sums=totals[m][k]/totals['base'][k],mean_ratio=statistics.mean(ratios),
                      worst=max(ratios),best=min(ratios),faster=sum(q<1 for q in ratios),
                      worst_leave_one_out=max(statistics.mean(ratios[:i]+ratios[i+1:]) for i in range(len(ratios))),
                      faster_repeats=sum(q<r for tab in scans.values() for q,r in zip(tab[m]['repeats'][k],tab['base']['repeats'][k])))
            if k!='process':require(abs(z[k]['mean_ratio']-totals[m]['mean_fraction_'+k])<1.e-10,'ratio mismatch')
        z['opened_same']=sum(marks[k,m]['opened']==marks[k,'base']['opened'] for k in sites)
        z['all_sites_exact']=totals[m]['equal']==len(sites)
    public=[m for m in PUBLIC if members[m]['all_sites_exact']]
    require(members['bounded']['all_sites_exact'] and members['deferred']['all_sites_exact'],'primary identity')
    keys={k:min(public,key=lambda x:totals[x][k]) for k in TIMES}
    fastest={k:min(PUBLIC,key=lambda x:totals[x][k]) for k in TIMES}
    best={k:min(public,key=lambda x:members[x][k]['mean_ratio']) for k in TIMES}
    totals_proof={k:sum(a[k] for a in stages.values()) for k in next(iter(stages.values()))}
    counts={k:sum(v['summary'][k] for (s,m),v in marks.items() if m=='base') for k in
            ('seed_candidates','started_pairs','reverse_checks','pieces','finished_tiles')}
    save=1.-totals['deferred']['cpu']/totals['bounded']['cpu']
    return dict(sites=sites,totals=totals,by_scan=scans,by_method=members,
                evidence=dict(by_site=stages,totals=totals_proof),counts=counts,
                exact_public=public,fastest_exact_sum=keys,fastest_exact_mean_fraction=best,
                fastest_public_sum=fastest,deferred_cpu_saved=save,consider_deferred=save>=.10,
                binaries={v+('_probe' if p else '_plain'):h for (v,p),h in bins.items()})
def check_rebuild(d,path):
    u=read(path)
    require(u['complete'] and len(u['rows'])==10 and u['current']==u['earlier']==d['pins'] and u['code']==d['code'],'rebuild')
    for a,b in zip(u['rows'],d['rows']):
        require(all(a.get(k)==b.get(k) for k in ['site','method','cycle','proof','opened','part']),'rebuild identity')
        require(sig(a)==sig(b),'rebuild output')
    return dict(same=10,site=u['case'],hash=sha(path))
def reject_examples(d):
    def replace(key,value):
        def edit(z):z['rows'][0][key]=value
        return edit
    def corrupt(z):
        for r in z['rows']:
            if r['site']==z['rows'][0]['site'] and r['method']=='bounded':
                first=next(iter(r['pages']))
                r['pages'][first]='9'*64
    def status(z):
        r=next(t for t in z['rows'] if t.get('opened'))
        r['opened'][0][1]=0
    def proof(z):
        r=next(t for t in z['rows'] if t.get('proof'))
        r['proof'][1]=r['proof'][2]+1
    def version(z):
        for r in z['rows']:
            if r['method']=='uncapped' and r['cycle']<0:r['binary']='1'*64
    def swapped(z):z['rows'][2],z['rows'][3]=z['rows'][3],z['rows'][2]
    tests=[replace('elapsed',0.),replace('method','limited'),replace('cycle',1),corrupt,status,proof,version,swapped,
           lambda z:z['rows'].pop(),lambda z:z['pins'].clear(),lambda z:z['rows'][7]['summary'].update(complete=False),
           lambda z:z['rows'][8]['summary'].update(covered_seeds=-1)]
    for i,edit in enumerate(tests):
        z=copy.deepcopy(d)
        edit(z)
        try:cases(z)
        except (RuntimeError,IndexError):continue
        raise AssertionError(('mutation survived',i))
    return len(tests)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=P,nargs='?')
    parser.add_argument('--save',action='store_true')
    parser.add_argument('--tests',action='store_true')
    parser.add_argument('--json',action='store_true')
    a=parser.parse_args()
    f=a.file or selected()
    d=read(f)
    report=summarize(d)
    if not a.file:
        require(d['action']=='transfer','mode')
        original=read(f.with_name(f.name.replace('-measure','-review')))
        require(original=={k:report[k] for k in ['sites','totals']},'saved numbers')
        report['rebuild']=check_rebuild(d,D/'final-check.json')
        for n in ('small_FiberTrace','small_TestCones'):
            require(read(D/'cone-build.json')['binaries'][n]==report['binaries']['cone_'+('plain' if n=='small_FiberTrace' else 'probe')],'binary')
    report['measured']=sha(f)
    report['programs']={x.name:sha(x) for x in (P(__file__),D/'repeat.py',D/'transfer.py')}
    if a.tests:report['rejected']=reject_examples(d)
    if a.save:
        require(not a.file and a.tests,'only save a verified, original measurement')
        rp.write(D/'comparison.json',report)
    if a.json:print(json.dumps(report,sort_keys=True,allow_nan=False))
    else:
        for m,t in report['totals'].items():
            u=report['by_method'][m]
            print(m,t['equal'],u['pages'],t['records'],t['vertices'],*[round(t[k],3) for k in TIMES],
                  *[round(u[k]['mean_ratio'],4) for k in TIMES])
        print(report['counts'],report['evidence']['totals'],report['exact_public'],report['deferred_cpu_saved'])
        if a.tests:print('Mutations rejected',report['rejected'])
if __name__=='__main__':
    require(__debug__,'assertions')
    main()
