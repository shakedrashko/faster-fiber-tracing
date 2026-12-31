"""Instrument a separate extension to validate capped ranking with a fixed schedule."""
from connected import *
import linkcheck as lk
AUDIT=D/'paired-module'
ORIG='ad3b61b24fa6c3f5669acb30f8d150ce0897986239882c31d20c940e474b71ae'
REPORT=D/'paired.json'
def stamps():
    return {f.name:sha(f) for f in (D/'paired.inc',D/'PAIRED.md',P(__file__),D/'with-tests.patch',
            D/'connected.py',D/'bridge.py',ROOT/'block/launch.py',ROOT/'block/guard.json',D/'bridge.json')}
def insert(villa):
    clean=villa/CORE/TX
    extended=D/'build'/CORE/TX
    assert sha(clean)==ORIG and sha(extended)==TRACE and sha(D/'with-tests.patch')==PATCH
    orig=clean.read_text()
    new=extended.read_text()
    start='[[nodiscard]] const std::vector<CandidateScore>& scoreCandidateTasks('
    stop='[[nodiscard]] float tracePointToPlaneSigned('
    assert orig.count(start)==orig.count(stop)==1
    whole=orig[orig.index(start):orig.index(stop)]
    assert whole.count('scoreCandidateTasks')==1
    for p,q in [
        (start,whole.replace('scoreCandidateTasks','scoreOriginalTasks')+start),
        ('bool scoreBoundedFrontier(','std::atomic<size_t> pairedDense{};\nbool scoreBoundedFrontier('),
        ('        field.sampleCandidateChannels(positions, directions, true, false,',
         '        pairedDense+=positions.size();\n        field.sampleCandidateChannels(positions, directions, true, false,'),
        ('        if (&batchScores != &fullScores) {',(D/'paired.inc').read_text()+'\n        if (&batchScores != &fullScores) {')]:
        assert new.count(p)==1
        new=new.replace(p,q)
    AUDIT.mkdir(exist_ok=True)
    src=AUDIT/'Paired.cpp'
    if src.exists():assert src.read_text()==new
    else:src.write_text(new)
    return src
def build_audit(villa):
    old_build,_=load_modules()
    src=insert(villa)
    old,=(B/'candidate/python/vc').glob('fiber_trace.*.so')
    data=read(ROOT/'block/modules/build.json')
    assert sha(old)==data['library']['candidate']['original']
    dest=AUDIT/'python/vc'
    dest.mkdir(parents=True,exist_ok=True)
    [row]=[r for r in read(B/'compile_commands.json') if r['file'].endswith('/'+TX) and 'candidate_core.dir/' in r['command']]
    cmd=shlex.split(row['command'])
    prev=P(row['file']).parents[2]
    for k,h in read(S/'code/patch.json')['changed'].items():
        assert sha(prev/k)==h and sha(D/'build'/CORE/k)==(TRACE if k==TX else h)
    assert cmd[0]=='/usr/bin/c++' and cmd[-1]==row['file'] and '-fPIC' in cmd
    idx=cmd.index('-o')+1
    orig=cmd[idx]
    obj=AUDIT/'Paired.o'
    cmd[-1]=str(src);cmd[idx]=str(obj)
    lk.cmd(cmd)
    link=lk.flags(lk.linkline(old),dest/old.name)
    assert link.count(orig)==1
    link[link.index(orig)]=str(obj)
    counter=ROOT/'block/modules/fiber_trace.o'
    assert sha(counter)==old_build['probe']
    lk.cmd(link+[counter,'-Wl,--wrap=open','-Wl,--wrap=open64'])
    [common]=(ROOT/'block/modules/candidate/python/vc').glob('volume.*.so')
    assert sha(common)==data['library']['base']['checked']
    shutil.copyfile(common,dest/common.name)
    modules=cli.validate(ENTRY/'pinned',ENTRY/'source.json',{'reference':ROOT/'block/modules/reference','candidate':AUDIT})
    assert modules['candidate']['volume']==modules['reference']['volume']
    rp.write(AUDIT/'build.json',dict(files=stamps(),source=sha(src),modules=modules,object=sha(obj),
             original=ORIG,extended=TRACE,probe=sha(counter)))
    print('Audit module',modules['candidate'])
def run_audit():
    assert not REPORT.exists()
    files=launch.valid()
    build=read(AUDIT/'build.json')
    assert build['files']==stamps()
    assert build['modules']==cli.validate(ENTRY/'pinned',ENTRY/'source.json',{'reference':ROOT/'block/modules/reference','candidate':AUDIT})
    base=AUDIT/('trial-'+str(time.time_ns()))
    base.mkdir()
    c=launch.config('two','limited')
    cfg=base/'config.json'
    rp.write(cfg,c)
    script=ENTRY/'pinned/volume-cartographer/scripts/run_fiber_stream_volume.py'
    env={**os.environ,'VC_BUILD_DIR':str(AUDIT)}
    err=base/'audit.log'
    with (base/'cli.log').open('xb') as o, err.open('xb') as e:
        subprocess.run([sys.executable,'-B',script,cfg,base/'out'],env=env,cwd=base,stdout=o,stderr=e,check=True,timeout=3600)
    [line]=[s for s in err.read_text().splitlines() if s.startswith('replayed ')]
    print(line,flush=True)
    row=dict(build=build,line=line,opened=launch.fetch_logs(base,files),**launch.readback(base/'out',c))
    row['result']=check_audit(row)
    rp.write(REPORT,row)
def check_audit(r):
    b=r['build']
    assert b['files']==stamps() and b['original']==ORIG and b['extended']==TRACE and sha(D/'with-tests.patch')==PATCH
    ref=read(D/'bridge.json')['build']
    assert b['probe']==ref['probe'] and b['modules']['reference']==ref['modules']['reference']
    assert b['modules']['candidate']['volume']==ref['modules']['candidate']['volume']
    assert b['modules']['candidate']['fiber_trace']!=ref['modules']['candidate']['fiber_trace']
    assert all(measure.hs(h) for h in [b['source'],b['object'],b['modules']['candidate']['fiber_trace']])
    assert r['effective']==measure.frame(2,'limited') and measure.hs(r['identity'])
    assert set(r['pages'])==set(r['by_tile'])=={'_'.join(map(str,k))+'.msgpack.zst' for k in measure.KEYS}
    assert all(measure.hs(h) for h in r['pages'].values()) and r['pieces']==sum(r['by_tile'].values())>0
    assert r['points']>=48*r['pieces'] and r['crossing']>0
    files=measure.manifest()
    assert set(r['opened'])<=set(files) and all(v and set(v)<={'fiber_trace','volume'} for v in r['opened'].values())
    assert all(any(k.startswith(t) for k in r['opened']) for t in ('original/sd2/2/0/','ct.zarr/2/'))
    s=r['summary']
    assert s['complete'] and s['workers']==2 and s['peak_active_fibers']==s['active_fiber_limit']==20
    assert s['total_tiles']==s['finished_tiles']==8 and s['started_pairs']==s['finished_pairs']>0 and s['pieces']==r['pieces']
    assert re.fullmatch(r'replayed(?: \d+){7}',r['line'])
    plain,checked,total,kept,wins,empty,calls=map(int,r['line'].split()[1:])
    assert total>=kept>=wins>=checked>0 and empty==0 and calls>=kept
    return dict(ordinary_batches=plain,replayed_batches=checked,upstream_tasks=total,retained=kept,ordered_winners=wins,
                sampled_points_including_fallback_attempts=calls,empty=empty)
if __name__=='__main__':
    assert __debug__ and sys.argv[1] in ('build','run','check')
    if sys.argv[1]=='build':build_audit(P(sys.argv[2]).resolve())
    else:
        if sys.argv[1]=='run':run_audit()
        r=read(REPORT)
        assert r['result']==check_audit(r)
        print(r['result'])
