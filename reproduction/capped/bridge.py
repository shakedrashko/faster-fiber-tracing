"""Compatibility of one installed extension with both archived user configurations."""
from pathlib import Path as P
import os,shlex,shutil,sys,subprocess,json,time,hashlib,re
D=P(__file__).resolve().parent
ROOT=D.parent
S=ROOT/'sheetnormal'
if not S.is_dir():S=ROOT/'sheet-normal'
ENTRY=ROOT/'entrypoint'
if not ENTRY.exists():ENTRY=S/'entrypoint'
sys.path[:0]=list(map(str,(S,ENTRY,ROOT/'block')))
import compare_cli as cli
from verify import rp,sha,read,TILES,integrity
from pair import PATCH,TRACE,TX,CORE
W=S/'work'
B=ENTRY/'build'
DEST=D/'module'
TABLE=[
('sheetnormal/reports/run-small-1798629054697440837.json','run-small-1798629054697440837/observations.json','38970cfe784a909fd4898ec24f1c9bf02815d30cccc200edf7a3b0f7f593ba56'),
('sheetnormal/reports/run-long-1798632912996960530.json','run-long-1798632912996960530/observations.json','39c2bd2d9be8c0a8d94e21be56fc20796cf2528f039b609a05e2dc8c8a36f619'),
('long-controls/reports/long-controls-1798638446030390541.json','long-controls-1798638446030390541/observed.json','9d77da8091069ec188bfe296be1d144211f4ccf5078c61dc3c63eb85a1967ef2')]
def refs():
    records=[]
    for name,lab,h in TABLE:
        f=ROOT/name
        if not f.is_file():f=W/lab
        assert sha(f)==h and read(f)['complete']
        records.append(read(f)['rows'])
    return records
def trials():
    for profile in ['small','long']:
        for site in TILES[profile]:
            for mode in ['main','mini-lazy']:yield profile,site,mode
def reference(arch,profile,site,mode):
    rows=arch[0 if profile=='small' else 1 if mode=='main' else 2]
    q=[r for r in rows if r['version']=='reference' and r['mode']==mode and r['site']==site and r['workers']==1]
    assert q and all(r['pages']==q[0]['pages'] and cli.cooked(r['summary'])==cli.cooked(q[0]['summary']) for r in q)
    return q[0]
def pin():
    return {p.name:sha(p) for p in (D/'BRIDGE.md',D/'bridge.py',D/'pair.py',D/'with-tests.patch',
            ENTRY/'compare_cli.py',ENTRY/'source.json',ROOT/'block/linkcheck.py',S/'code/checks.json',
            ROOT/'long-controls/extra-1.json')}
def build():
    import linkcheck as lk
    src=D/'build'/CORE/TX
    assert sha(src)==TRACE and sha(D/'with-tests.patch')==PATCH
    old,=(B/'candidate/python/vc').glob('fiber_trace.*.so')
    data=read(ROOT/'block/modules/build.json')
    assert sha(old)==data['library']['candidate']['original']
    dest=DEST/'python/vc'
    dest.mkdir(parents=True,exist_ok=True)
    [row]=[r for r in read(B/'compile_commands.json') if r['file'].endswith('/'+TX) and 'candidate_core.dir/' in r['command']]
    cmd=shlex.split(row['command'])
    prev=P(row['file']).parents[2]
    q=read(S/'code/patch.json')
    for k,h in q['changed'].items():
        assert sha(prev/k)==h and sha(D/'build'/CORE/k)==(TRACE if k==TX else h)
    assert cmd[0]=='/usr/bin/c++' and cmd[-1]==row['file'] and '-fPIC' in cmd
    idx=cmd.index('-o')+1
    orig=cmd[idx]
    obj=DEST/'extension.o'
    cmd[-1]=str(src);cmd[idx]=str(obj)
    lk.cmd(cmd)
    link=lk.flags(lk.linkline(old),dest/old.name)
    assert link.count(orig)==1
    link[link.index(orig)]=str(obj)
    counter=ROOT/'block/modules/fiber_trace.o'
    assert sha(counter.with_suffix('.cpp'))==data['library']['candidate']['counter']
    lk.cmd(link+[counter,'-Wl,--wrap=open','-Wl,--wrap=open64'])
    [common]=(ROOT/'block/modules/candidate/python/vc').glob('volume.*.so')
    assert sha(common)==data['library']['base']['checked']
    shutil.copyfile(common,dest/common.name)
    modules=cli.validate(ENTRY/'pinned',ENTRY/'source.json',{'reference':ROOT/'block/modules/reference','candidate':DEST})
    assert modules['candidate']['volume']==modules['reference']['volume']
    rp.write(DEST/'build.json',dict(pins=pin(),source=TRACE,modules=modules,object=sha(obj),probe=sha(counter)))
    print('linked',modules['candidate'],flush=True)
def load_data(profile,needed):
    keys={p.as_posix():rec['sha256'] for p,url,rec in rp.declare(profile)}
    folder=W/('inputs-'+profile)
    if profile=='long':
        extra=ROOT/'long-controls/extra-1.json'
        folder=W/('long-'+sha(extra)[:14])
        keys.update({k:v['sha256'] for k,v in read(extra).items()})
    if needed:
        assert set(keys)=={p.relative_to(folder).as_posix() for name in ['original','ct.zarr'] for p in (folder/name).rglob('*') if p.is_file()}
        assert all(sha(folder/k)==v for k,v in keys.items())
    return folder,keys
def verify(row,old,profile,site,mode,keys):
    e=reference(old,profile,site,mode)
    assert (row['profile'],row['site'],row['mode'])==(profile,site,mode)
    assert row['pages']==e['pages'] and cli.cooked(row['summary'])==cli.cooked(e['summary'])
    assert row['points']==e['read']['vertices'] and row['policy']=='neural-volume+width+reverse-v1'
    live=row['effective']
    assert live['keys_xyz']==[list(TILES[profile][site])] and live['stream']['workers']==1
    assert live['stream']['box_base_xyz']==e['read']['config']['box_base_xyz']
    assert live['stream']['ct_level']==2 and live['stream']['maximum_base']==e['read']['config']['maximum_base']
    cfg=live['trace']
    assert (cfg['lazy_lookahead'],cfg['lookahead_parent_cap'],cfg['sampling_window_voxels'])==((True,32,24) if mode=='mini-lazy' else (False,32,64))
    assert row['elapsed']>=row['summary']['wall_seconds']>0
    assert set(row['opened'])<=set(keys) and all(set(v) in ({'volume'},{'fiber_trace'},{'fiber_trace','volume'}) for v in row['opened'].values())
    assert all(any(k.startswith(prefix) for k in row['opened']) for prefix in ('original/sd2/2/0/','ct.zarr/2/'))
def check(p):
    old=refs()
    doc=read(p)
    assert doc['complete'] and doc['build']['pins']==pin() and doc['code']==integrity()
    assert doc['build']['source']==TRACE and sha(D/'with-tests.patch')==PATCH
    assert doc['previous']==[r[-1] for r in TABLE]
    assert len(doc['rows'])==len(list(trials()))==10
    for row,(profile,site,mode) in zip(doc['rows'],trials()):
        verify(row,old,profile,site,mode,load_data(profile,False)[1])
    print('One extension reproduced',len(doc['rows']),'launches, points by configuration',
          {m:sum(q['points'] for q in doc['rows'] if q['mode']==m) for m in ('main','mini-lazy')})
def run():
    from launch import fetch_logs
    arch=refs()
    data={t:load_data(t,True) for t in ('small','long')}
    mods=read(DEST/'build.json')
    assert mods['pins']==pin()
    assert mods['modules']==cli.validate(ENTRY/'pinned',ENTRY/'source.json',{'reference':ROOT/'block/modules/reference','candidate':DEST})
    doc=dict(code=integrity(),build=mods,previous=[r[-1] for r in TABLE],rows=[],complete=False)
    base=D/('cli-'+str(time.time_ns()))
    base.mkdir()
    for j,(profile,site,mode) in enumerate(trials()):
        folder=base/('job-%02d'%j)
        folder.mkdir()
        inputs,allowed=data[profile]
        cfg=cli.config(rp.HERE,profile,site,inputs)
        if mode=='mini-lazy':cfg['trace'].update(lazy_lookahead=True,sampling_window_voxels=24)
        f=folder/'config.json'
        cli.save(f,cfg)
        os.chdir(folder)
        row=cli.runone('extended',cfg,f,ENTRY/'pinned',DEST,folder/'out')
        row.update(site=site,profile=profile,mode=mode,opened=fetch_logs(folder,allowed))
        verify(row,arch,profile,site,mode,allowed)
        doc['rows'].append(row)
        rp.write(base/'partial.json',doc)
    doc['complete']=True
    out=D/'bridge.json'
    rp.write(out,doc)
    check(out)
if __name__=='__main__':
    assert __debug__
    dict(build=build,run=run,check=lambda:check(D/'bridge.json'))[sys.argv[1]]()
