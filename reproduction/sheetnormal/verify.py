"""Recompute the evidence from the paired runner. Native outputs are optional for recorded trials."""
from pathlib import Path as P
import sys,re,itertools,argparse,math,json
ROOT=P(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'code'))
import replay as rp
from replay import require,sha,read,validate,sig,integrity,declare,PROFILE,PIN

TILES={'small':{'east':(167,128,156),'west':(88,127,156),'north':(127,96,319),'south':(128,159,215)},
       'short':{'east':(41,32,39),'north':(32,24,80)},'long':{'east':(41,32,39)}}
ALT=[('reference','uncapped'),('reference','lazy'),('reference','cap64'),('candidate','mini'),('reference','mini-lazy')]
def box(profile,site):
    if profile=='small':
        c=read(rp.HERE/'cases.json')['sites'][site]['center_xyz']
        return [[x+i for x in c] for i in (-384,384)]
    if profile=='short':
        c=read(rp.HERE/'extended.json')['sites'][site]['center']
        return [[x+i for x in c] for i in (-640,640)]
    return [[19968,15360,19000],[22528,17920,21000]]
def page(row,root):
    return root/row['part']/'tiles'/next(iter(row['pages']))
def checkrow(row,n,profile,site,allowed,folder=None,flat=False):
    require(row['part']=='case-%03d'%n and row['site']==site,'case order')
    require(row['version'] in ('candidate','reference') and type(row['probe'])==bool,'version or probe')
    require(row['workers'] in (1,2) and (row['workers']==1 or row['version']=='candidate'),'worker count')
    validate(row,profile,site)
    require(row['read']['config']['box_base_xyz']==box(profile,site),'box')
    tile=TILES[profile][site]
    require(row['read']['tiles']==[list(tile)],'unexpected seed')
    name='_'.join(map(str,tile))+'.msgpack.zst'
    require(list(row['pages'])==[name],'page name')
    if folder is not None:
        f=folder/row['part']/name if flat else page(row,folder)
        require(sha(f)==row['pages'][name],'hash '+str(f))
        if not flat:
            p=f.parent.parent
            require(read(p/'summary.json')==row['summary'],'raw counters')
            q=read(p/'checked.json')
            require(q['config'].pop('ct_locator').endswith('ct.zarr') and q==row['read'],'raw readback')
            if row['probe']:
                keys=(p/'input-keys.tsv').read_text().splitlines()
                require(sorted(keys)==[k+'\t1' for k in row['opened']],'raw probe list')
    require(re.fullmatch(r'[a-f0-9]{64}',row['binary']),'binary hash')
    require(math.isfinite(row['elapsed']) and row['elapsed']>=row['summary']['wall_seconds']-.01,'process time')
    if row['probe']:
        keys=row['opened']
        require(keys==sorted(set(keys)) and set(keys)<=allowed,'unknown request')
        require(all(any(k.startswith(s) for k in keys) for s in ('ct.zarr/2/','original/sd2/2/0/')),'missing channel')
    else:require('opened' not in row,'non-probe opened')
def version(r):
    return r['version'],r['mode'],r['workers'],r['probe']
def experiment(data,folder=None,flat=False,need_pairs=True):
    require(data['source']==integrity() and data['pin']==PIN and data['complete'] is True,'code mismatch or incomplete')
    profile=data['profile']
    sites=data['sites']
    require(len(set(sites))==len(sites)>0 and set(sites)<=set(TILES[profile]),'site list')
    require(1<=data['repeats']<=5,'repeats')
    allowed={k.as_posix() for k,u,v in declare(profile) if not k.name.startswith('.')}
    trials=data['rows']
    begin=0
    binaries={}
    flags=set()
    out={}
    for j,site in enumerate(sites):
        batch=list(itertools.takewhile(lambda r:r['site']==site,trials[begin:]))
        require(len(batch)>=2,'missing audit')
        for n,row in enumerate(batch,begin):
            checkrow(row,n,profile,site,allowed,folder,flat)
            key=(row['version'],row['workers'],row['probe'])
            require(binaries.setdefault(key,row['binary'])==row['binary'],'changed binary')
        begin+=len(batch)
        expected=[(v,'main',1,True) for v in ('candidate','reference')]
        schedule=any(r['workers']==2 for r in batch)
        controls=any(r['mode']!='main' for r in batch)
        flags.add((schedule,controls,len(batch)==2))
        if len(batch)>2 or need_pairs:
            for rep in range(data['repeats']):
                order=['candidate','reference']
                if (j+rep)%2:order.reverse()
                expected.extend((v,'main',1,False) for v in order)
            if schedule:
                require(profile!='long','scheduler profile')
                expected.extend([('candidate','main',2,False)]*2)
            if controls:expected.extend((v,m,1,p) for v,m in ALT for p in (True,False))
        require([version(r) for r in batch]==expected,'incomplete or unexpected comparisons')
        anchor=sig(batch[1])
        audits={'main':anchor}
        for row in batch:
            name=row['mode']
            if name!='main' and row['probe']:audits[name]=sig(row)
            require(sig(row)==audits[name],'readback, counts or packed bytes differ within '+name)
        out[site]=batch
    require(begin==len(trials) and len(flags)==1,'extra rows or unmatched controls')
    return out

def assess(batch):
    ref=batch[1]
    s=ref['summary']
    groups={}
    for row in batch:
        v,m,w,p=version(row)
        if p:continue
        k=v if w==1 and m=='main' else ('ordered2' if w!=1 else m)
        dst=groups.setdefault(k,dict(wall=[],cpu=[],whole_process=[],same_page=row['pages']==ref['pages'],
                                      same_counts_and_page=sig(row)==sig(ref)))
        for key in ['wall','cpu']:dst[key].append(row['summary'][key+'_seconds'])
        dst['whole_process'].append(row['elapsed'])
    means={k:{t:sum(z[t])/len(z[t]) for t in ('wall','cpu','whole_process')} for k,z in groups.items()}
    return dict(tile=ref['read']['tiles'][0],pieces=s['pieces'],vertices=ref['read']['vertices'],
                pairs=s['finished_pairs'],reverse=s['reverse_checks'],pages=ref['pages'],
                probe_keys=[len(row['opened']) for row in batch[:2]],
                probes_same_set=batch[0]['opened']==batch[1]['opened'],groups=groups,mean_seconds=means)
def summarize(d,rows):
    details={k:assess(v) for k,v in rows.items()}
    first=next(iter(details.values()))
    totals={}
    # Equal weight for each tile. Sum each tile's repeat mean, never audit timings.
    for k in first['groups']:
        x={m:sum(t['mean_seconds'][k][m] for t in details.values()) for m in ('wall','cpu','whole_process')}
        for f in ('same_page','same_counts_and_page'):x[f]=sum(t['groups'][k][f] for t in details.values())
        totals[k]=x
    for t in totals.values():
        for k in ('wall','cpu','whole_process'):t[k+'_ratio']=totals['reference'][k]/t[k]
    return dict(profile=d['profile'],trials=len(d['rows']),sites=details,totals=totals)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reports',nargs='*',type=P,help='recorded JSON or fresh observations.json with its outputs')
    p.add_argument('--cache',type=P,help='optional private page cache by run and case')
    p.add_argument('--json',action='store_true')
    args=p.parse_args()
    files=args.reports or sorted((ROOT/'reports').glob('run-*.json'))
    require(files,'no reports')
    results={}
    seen={}
    for f in files:
        d=read(f)
        native=f.name=='observations.json'
        name=f.parent.name if native else f.stem
        require(name not in results,'duplicate name')
        folder=f.parent if native else args.cache/name if args.cache else None
        groups=experiment(d,folder,flat=not native)
        for site,r in groups.items():
            anchor=sig(r[1])
            require(seen.setdefault((d['profile'],site),anchor)==anchor,'different outputs between runs')
        info=summarize(d,groups)
        results[name]=info
        if not args.json:
            print(name,len(d['rows']),'runs','pages rehashed' if folder else 'records only')
            for site,z in info['sites'].items():
                print(site,z['vertices'],'vertices',z['pairs'],'pairs',z['reverse'],'reverse checks',z['probe_keys'],'audited files')
            print('source / variant   wall s   ratio   CPU s   ratio   same pages / sites')
            for k,x in info['totals'].items():
                print('%-16s %8.2f %6.2f %8.2f %6.2f     %d/%d'%(k,x['wall'],x['wall_ratio'],x['cpu'],x['cpu_ratio'],x['same_page'],len(groups)))
    if args.json:print(json.dumps(results,allow_nan=False,indent=1))
if __name__=='__main__':main()
