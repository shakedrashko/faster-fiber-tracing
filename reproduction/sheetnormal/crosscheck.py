"""Link the unmodified Python launches to the native comparisons without importing the bindings."""
from pathlib import Path as P
from statistics import mean
import sys,math,json,re,copy
from verify import ROOT,read,require,sha,integrity,experiment,PIN,sig,rp,PROFILE,TILES,box
ENTRY=ROOT/'entrypoint' if (ROOT/'entrypoint').is_dir() else ROOT.parent/'entrypoint'
def digest(h):
    return type(h)==str and re.fullmatch('[a-f0-9]{64}',h)
def spec(profile,site):
    size,dist,active,sites=PROFILE[profile]
    require(site in sites,'unknown site')
    raw=(ROOT/'code/paris4-trace.template.txt').read_text()
    c=json.loads(raw.replace('$'+'{TRACE_ACTIVE_FIBERS}',str(active)).replace('$'+'{TRACE_WORKERS}','1'))
    require(len(c['trace'])==41 and not c['trace']['lazy_lookahead'],'wrong recipe')
    require(c.pop('cache_bytes')=='auto','cache example')
    c['prediction_manifest']='original/.zattrs'
    c['source_identity']='fixture:'+read(ROOT/'code/source.json')['manifest_sha256']
    c['chunks']['core_base']=size
    c['keys_xyz']=[list(TILES[profile][site])]
    c['stream'].update(seed_workers=1,box_base_xyz=box(profile,site),ct_locator='ct.zarr',
                       admit_batch=16,max_open=1,maximum_base=dist)
    c['reverse_policy_version']=1
    return c
def checked(x,anchors):
    require(x['complete'] is True and x['files']==integrity(),'incomplete or inconsistent runner')
    require(x['driver']==sha(ENTRY/'compare_cli.py') and x['launcher_pin']==sha(ENTRY/'source.json'),'launcher changed')
    src=read(ENTRY/'source.json')
    require(src['pin']==PIN,'pin')
    versions=['reference','candidate']
    modules=x['module_sha']
    require(set(modules)==set(versions),'module list')
    for k,m in modules.items():
        require(set(m)=={'volume','fiber_trace'} and all(digest(v) for v in m.values()),'module hashes')
    a,b=[modules[v] for v in versions]
    require(a['volume']==b['volume'] and a['fiber_trace']!=b['fiber_trace'],'binary identity')
    profile=x['profile']
    sites=x['sites']
    require(sites and len(set(sites))==len(sites) and set(sites)<=set(TILES[profile]),'sites')
    repeats=x['repeats']
    require(1<=repeats<=5 and len(x['rows'])==len(sites)*repeats*2,'count')
    rows=iter(x['rows'])
    stats={}
    for i,site in enumerate(sites):
        key=profile,site
        require(key in anchors,'no native results for '+site)
        anchor=anchors[key]
        expected=spec(profile,site)
        identity=None
        pairs={v:[] for v in versions}
        for rep in range(repeats):
            for v in reversed(versions) if (i+rep)%2 else versions:
                r=next(rows)
                require((r['site'],r['repeat'],r['version'])==(site,rep,v),'order')
                require(r['folder']==site+'-'+str(rep)+'-'+v and digest(r['identity']),'trial id')
                require(digest(r['entry']) and r['policy']=='neural-volume+width+reverse-v1','entry')
                if identity is None:identity=r['identity'],r['effective'],r['entry']
                require(identity==(r['identity'],r['effective'],r['entry']),'config differs between runs')
                cfg=r['effective']
                require(set(cfg)==set(expected),'top-level config')
                require(all(cfg[k]==expected[k] for k in expected if k!='trace'),'launcher changed stream')
                for k,val in expected['trace'].items():
                    require(k in cfg['trace'] and val==cfg['trace'][k],'trace '+k)
                require(cfg['stream']['workers']==r['summary']['workers']==1,'workers')
                require(r['pages']==anchor['pages'] and r['points']==anchor['read']['vertices'],'page mismatch')
                counts={k:v for k,v in r['summary'].items() if 'seconds' not in k and k not in ('workers','busy_workers','queued_jobs')}
                require(counts==anchor['summary'],'counters differ')
                z=[r['summary']['wall_seconds'],r['summary']['cpu_seconds'],r['elapsed']]
                require(all(math.isfinite(a) and a>0 for a in z) and z[2]>=z[0]-.01,'times')
                pairs[v].append(z)
        stats[site]=dict(points=anchor['read']['vertices'],pieces=anchor['summary']['pieces'],page=anchor['pages'],
            seconds={v:dict(zip(('stream','cpu','process'),map(mean,zip(*pairs[v])))) for v in versions})
    total={v:{k:sum(s['seconds'][v][k] for s in stats.values()) for k in ('stream','cpu','process')} for v in versions}
    return dict(profile=profile,repeats=repeats,sites=stats,totals=total)
def review(full=False,root=ROOT/'reports',launches=ENTRY/'reports'):
    anchors={}
    for path in sorted(root.glob('run-*.json')):
        record=read(path)
        for site,batch in experiment(record).items():
            key=record['profile'],site
            h=sig(batch[1])
            require(anchors.setdefault(key,h)==h,'different native results')
    seen=set()
    data={}
    for path in sorted(launches.glob('launch-*.json')):
        report=read(path)
        x=checked(report,anchors)
        require(re.fullmatch('launch-'+x['profile']+'-[0-9]+[.]json',path.name),'name')
        data[path.name]=x
        seen.update((x['profile'],s) for s in x['sites'])
    require(bool(data),'no launches')
    if full:require(seen==set(anchors),'missing launcher for '+str(set(anchors)-seen))
    if (ROOT/'launch-summary.json').exists():require(read(ROOT/'launch-summary.json')==data,'summary mismatch')
    for k in ('trace','counter','page','points','order','binary','driver','incomplete'):
        y=copy.deepcopy(report)
        t=y['rows'][0]
        if k=='trace':t['effective']['trace']['lazy_lookahead']=True
        if k=='counter':t['summary']['pieces']+=1
        if k=='page':t['pages']={}
        if k=='points':t['points']+=1
        if k=='order':y['rows'].reverse()
        if k=='binary':y['module_sha']['candidate']=y['module_sha']['reference']
        if k=='driver':y['driver']=''
        if k=='incomplete':y['complete']=False
        try:checked(y,anchors)
        except RuntimeError:continue
        raise RuntimeError('negative control failed: '+k)
    return data
if __name__=='__main__':
    stats=review('--full' in sys.argv)
    if '--json' in sys.argv:print(json.dumps(stats,allow_nan=False,sort_keys=True,indent=1))
    else:
        for name,r in stats.items():
            t=r['totals']
            print(name,len(r['sites']),'tiles',r['repeats'],'pairs per tile')
            for k in t['reference']:
                print(k,*[round(t[v][k],3) for v in ('reference','candidate')],round(t['reference'][k]/t['candidate'][k],3))
        print('Native and launcher pages and counters match. Eight rejection checks passed.')
