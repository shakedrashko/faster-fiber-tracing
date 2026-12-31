"""Verify the additional workload records using only the Python standard library."""
from verify import ROOT as D,sha,read,require,experiment
import sys,json,copy,re,statistics
import neighbors as nb
import controls as ct
def reject(fn,what):
    try:fn()
    except (RuntimeError,AssertionError):return
    raise RuntimeError('missed damaged record '+what)
def compare_neighbors(x,plain):
    require(x['sites']==list(nb.SITES) and len(x['rows'])==136,'four sites')
    t=nb.review(x)
    for row in x['rows']:
        a,w,o=nb.MODES[row['mode']]
        require(row['binary']==plain[a,row['probe'],o],'unexpected program')
        require(row['elapsed']>=row['summary']['wall_seconds']-.01,'process time')
    results={}
    for mode in nb.MODES:
        a=[s['methods'][mode] for s in t.values()]
        sums={k:sum(r[k] for r in a) for k in ('same_pages','same_all','pages_repeat','counts_repeat')}
        sums.update({u:sum(r['seconds'][u] for r in a) for u in ('wall','cpu')})
        results[mode]=sums
    return dict(sites=t,overall=results)
def review(allow_partial=False):
    base=list((D/'reports').glob('run-small-*.json'))
    require(len(base)==1,'missing baseline')
    plain={}
    data=read(base[0])
    experiment(data)
    for row in data['rows']:
        k=row['version'],row['probe'],int(row['workers']==2)
        require(plain.setdefault(k,row['binary'])==row['binary'],'unstable executable')
    runs={}
    for f in sorted((D/'neighbors').glob('neighbors-*.json')):
        x=read(f);slots=x['slots']
        require(re.fullmatch('neighbors-'+str(slots)+'-[0-9]+[.]json',f.name) and str(slots) not in runs,'filename')
        runs[str(slots)]=dict(name=f.name,**compare_neighbors(x,plain))
        for k,v in [('slots',3),('probe',False),('binary','a'*64)]:
            a=copy.deepcopy(x)
            a['rows'][0][k]=v
            reject(lambda:compare_neighbors(a,plain),k)
        a=copy.deepcopy(x)
        a['rows'][0]['read']['config']['max_open']=0
        reject(lambda:compare_neighbors(a,plain),'settings')
    if not allow_partial:require(set(runs)=={'1','2'},'two open-tile settings')
    alternatives={}
    for f in sorted((D/'controls').glob('controls-*.json')):
        q=read(f)
        require(re.fullmatch('controls-[0-9]+[.]json',f.name),'filename')
        require(re.fullmatch('run-short-[0-9]+[.]json',q['base']),'baseline name')
        prior=D/'reports'/q['base']
        alternatives[f.name]=ct.review(q,prior)
        for k,v in [('binary','f'*64),('cycle',0),('workers',3)]:
            a=copy.deepcopy(q);a['rows'][0][k]=v
            reject(lambda:ct.review(a,prior),k)
        a=copy.deepcopy(q)
        r=a['rows'][0]
        r['pages'][next(iter(r['pages']))]='0'*64
        reject(lambda:ct.review(a,prior),'page')
    if not allow_partial:require(len(alternatives)==1,'control runs')
    return dict(neighbors=runs,controls=alternatives)
def describe(r):
    lines=['## Eight neighboring tiles and parallel execution','',
            'Each site contributes six timing runs per configuration. The reference is the first standard one-worker result at that site and open-tile limit. All eight compressed pages must match for a run to count. Stable counters include all decisions checked in the one-tile test. A different seed schedule can change the result even when the search gives the same answer for a fixed input. See the [protocol](REPETITIONS.md) and [complete data](stability.json).','',
            '| Open tiles | Implementation | Wall s | CPU s | Pages match / 24 | Also counters / 24 | Sites with repeatable pages / 4 |',
            '|---:|---|---:|---:|---:|---:|---:|']
    names={'base':'Upstream, one worker','patch':'Bounded, one worker','base2':'Upstream, two workers','patch2':'Bounded, two workers','ordered2':'Bounded, two workers, ordered'}
    for key,runs in r['neighbors'].items():
        for k in nb.MODES:
            v=runs['overall'][k]
            lines.append(f"| [{key}](neighbors/{runs['name']}) | {names[k]} | {v['wall']:.3f} | {v['cpu']:.3f} | {v['same_pages']} | {v['same_all']} | {v['pages_repeat']} |")
    lines+=['','Times are sums of the four site averages. Reproducibility refers to the recorded repetitions. Ordered execution is a separate patch and does not establish determinism at all worker counts. To isolate the change to direction search, use one worker.']
    for k,ctrl in r['controls'].items():
        lines+=['','## Existing speed options on the 512 seed tiles','',
            'The two short-travel regions were repeated with the [alternative settings](CONTROL.md) and the same executables. Reference pages and counters are from the paired standard experiment. Timings are sums of two site averages. See [measurements](controls/'+k+').','',
            '| Search | Wall s | CPU s | Page matches / 2 | Also counters / 2 |',
            '|---|---:|---:|---:|---:|']
        desc={'bounded':'Bounded','mini':'Bounded, window 24','uncapped':'Upstream lazy, no cap','lazy32':'Upstream lazy, cap 32','cap64':'Upstream lazy, cap 64','mini-lazy':'Upstream lazy, cap 32, window 24'}
        for m in ct.METHODS:
            v=ctrl['overall'][m]
            lines.append(f"| {desc[m]} | {v['wall']:.3f} | {v['cpu']:.3f} | {v['page']} | {v['equal']} |")
    return '\n'.join(lines)
if __name__=='__main__':
    report=review('--partial' in sys.argv)
    if '--json' in sys.argv:print(json.dumps(report,sort_keys=True))
    else:
        if (D/'stability.json').exists():require(report==read(D/'stability.json'),'table differs')
        print(describe(report))
