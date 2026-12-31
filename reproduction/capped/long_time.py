"""Time a fully capped comparison using the ordinary Python launcher and matching read instrumentation."""
from bridge import *
from statistics import fmean
ORDER=['reference','candidate','candidate','reference']
OUT=D/'long-time.json'
def stamp():
    return {p.name:sha(p) for p in [D/'long_time.py',D/'LONG.md',D/'bridge.json']}
def analyze(doc):
    proof=read(D/'bridge.json')
    assert doc['pins']==stamp() and doc['build']==proof['build'] and doc['build']['pins']==pin()
    assert proof['complete'] and doc['code']==proof['code']==integrity()
    assert doc['complete'] and len(doc['rows'])==4
    profile='long';site='east';mode='mini-lazy'
    arch=refs()
    keys=load_data(profile,False)[1]
    trial,=[r for r in proof['rows'] if (r['profile'],r['site'],r['mode'])==(profile,site,mode)]
    observed=[]
    for i,row in enumerate(doc['rows']):
        assert row['version']==ORDER[i] and row['modules']==doc['build']['modules'][ORDER[i]]
        assert row['modules']['volume']==doc['build']['modules']['reference']['volume']
        verify(row,arch,profile,site,mode,keys)
        for k in ('effective','identity','pages','points','policy','entry'):assert row[k]==trial[k],k
        assert 0<row['summary']['cpu_seconds']
        observed.append(len(row['opened']))
    results={}
    for name in ('command','native','cpu'):
        times=[r['elapsed'] if name=='command' else r['summary']['wall_seconds' if name=='native' else 'cpu_seconds'] for r in doc['rows']]
        a=fmean([times[0],times[3]]);b=fmean([times[1],times[2]])
        results[name]=dict(seconds=times,reference=a,extended=b,paired=[times[0]/times[1],times[3]/times[2]],ratio=a/b,saved=1-b/a)
    z=results['command']
    return dict(times=results,gate=min(z['paired'])>1 and z['saved']>=.15,opened=observed,points=trial['points'],pages=trial['pages'])
def execute():
    from launch import fetch_logs
    arch=refs()
    profile='long';site='east';mode='mini-lazy'
    inputs,allowed=load_data(profile,True)
    dirs={'reference':ROOT/'block/modules/reference','candidate':DEST}
    mods=read(DEST/'build.json')
    assert mods['pins']==pin() and mods['modules']==cli.validate(ENTRY/'pinned',ENTRY/'source.json',dirs)
    assert mods==read(D/'bridge.json')['build']
    doc=dict(code=integrity(),build=mods,pins=stamp(),rows=[],complete=False)
    base=D/('long-cli-'+str(time.time_ns()))
    base.mkdir()
    cfg=cli.config(rp.HERE,profile,site,inputs)
    cfg['trace'].update(lazy_lookahead=True,sampling_window_voxels=24)
    for j,key in enumerate(ORDER):
        work=base/('job-%02d'%j)
        work.mkdir()
        f=work/'config.json'
        cli.save(f,cfg)
        os.chdir(work)
        row=cli.runone(key,cfg,f,ENTRY/'pinned',dirs[key],work/'out')
        row.update(site=site,profile=profile,mode=mode,opened=fetch_logs(work,allowed),modules=mods['modules'][key])
        verify(row,arch,profile,site,mode,allowed)
        doc['rows'].append(row)
        rp.write(base/'partial.json',doc)
    doc['complete']=True
    doc['result']=analyze(doc)
    assert not OUT.exists()
    rp.write(OUT,doc)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['run'],['check'])
    if sys.argv[1]=='run':execute()
    d=read(OUT)
    result=analyze(d)
    assert result==d['result']
    print(result)
