"""Independent replay of selected continuations. Excluded from all elapsed comparisons."""
from run_region import *
import paired as ps
from paired import CORE,TX,S,B,TRACE,PATCH,ORIG,lk,shlex,shutil,cli,load_modules,ENTRY,ROOT
CAPPED=cc.D
AUDIT=D/'full-replay'
def stamps():
    return {f.name:sha(f) for f in (BASE/'live-decisions/validate.inc',P(__file__),D/'REPLAY-PLAN.md',
            CAPPED/'with-tests.patch',CAPPED/'paired.py',CAPPED/'bridge.json',D/'run_region.py')}
def insert(villa):
    clean=villa/CORE/TX
    extended=CAPPED/'build'/CORE/TX
    assert sha(clean)==ORIG and sha(extended)==TRACE and sha(CAPPED/'with-tests.patch')==PATCH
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
        ('                evaluatedChildCandidates = scoringScratch.tasks.size();',
         (BASE/'live-decisions/validate.inc').read_text()+'\n                evaluatedChildCandidates = scoringScratch.tasks.size();')]:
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
        assert sha(prev/k)==h and sha(CAPPED/'build'/CORE/k)==(TRACE if k==TX else h)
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
def check_audit(mode,r,doc):
    assert doc['mode']==mode and doc['result']==verify(doc)
    assert r['audit_script']==sha(P(__file__)) and r['protocol']==sha(D/'REPLAY-PLAN.md')
    assert r['source']==sha(D/(mode+'.json')) and r['identity']==doc['rows'][0]['identity']
    assert r['summary']['seed_candidates']==doc['rows'][0]['summary']['seed_candidates']
    b=r['build']
    assert b['files']==(ps.stamps() if mode=='limited' else stamps())
    assert b['original']==ORIG and b['extended']==TRACE and sha(CAPPED/'with-tests.patch')==PATCH
    ref=doc['build']
    assert b['probe']==ref['probe'] and b['modules']['reference']==ref['modules']['reference']
    assert b['modules']['candidate']['volume']==ref['modules']['candidate']['volume']
    assert b['modules']['candidate']['fiber_trace']!=ref['modules']['candidate']['fiber_trace']
    assert all(m.hs(h) for h in [b['source'],b['object'],b['modules']['candidate']['fiber_trace']])
    assert r['effective']==expected(mode)
    assert set(r['pages'])==set(r['by_tile'])==set(doc['rows'][0]['pages'])
    assert all(m.hs(h) for h in r['pages'].values()) and r['pieces']==sum(r['by_tile'].values())>0
    assert r['points']>=48*r['pieces'] and r['crossing']>0
    files=inventory(r['extra'])
    assert set(doc['extra'])<=set(r['extra']) and all(files[k]==v for k,v in doc['extra'].items())
    assert set(r['opened'])<=set(files) and all(v and set(v)<={'fiber_trace','volume'} for v in r['opened'].values())
    assert all(any(k.startswith(t) for k in r['opened']) for t in (H,T))
    s=r['summary']
    assert s['complete'] and s['workers']==THREADS and s['peak_active_fibers']==s['active_fiber_limit']==10*THREADS
    assert s['total_tiles']==s['finished_tiles']==64 and s['started_pairs']==s['finished_pairs']>0 and s['pieces']==r['pieces']
    assert re.fullmatch(r'replayed(?: \d+){7}',r['line'])
    plain,checked,total,kept,wins,empty,calls=map(int,r['line'].split()[1:])
    assert total>=kept>=wins>=checked>0 and empty==0 and calls>=kept and plain>=0
    return dict(ordinary_batches=plain,replayed_batches=checked,upstream_tasks=total,retained=kept,
        ordered_winners=wins,sampled_points_including_fallback_attempts=calls,empty=empty)
def replay(mode,doc,file):
    assert not file.exists() and doc['result']==verify(doc)
    audit=ps.AUDIT if mode=='limited' else AUDIT
    b=read(audit/'build.json')
    assert b['files']==(ps.stamps() if mode=='limited' else stamps())
    assert b['modules']==cli.validate(ENTRY/'pinned',ENTRY/'source.json',{'reference':ROOT/'block/modules/reference','candidate':audit})
    extra=read(D/'extra.json') if (D/'extra.json').exists() else {}
    cache=inventory(extra)
    assert set(cache)=={p.relative_to(INPUT).as_posix() for p in INPUT.rglob('*') if p.is_file()}
    assert all(sha(INPUT/k)==r['sha256'] for k,r in cache.items())
    base=D/('replay-'+mode+'-'+str(time.time_ns()))
    base.mkdir()
    cfg=base/'config.json'
    c=build_config(mode)
    rp.write(cfg,c)
    script=ENTRY/'pinned/volume-cartographer/scripts/run_fiber_stream_volume.py'
    env={**os.environ,'VC_BUILD_DIR':str(audit)}
    err=base/'audit.log'
    log=base/'cli.log'
    with log.open('xb') as o,err.open('xb') as e:
        p=subprocess.run([sys.executable,'-B',script,cfg,base/'out'],env=env,cwd=base,stdout=o,stderr=e,timeout=28000)
    if p.returncode:raise RuntimeError((p.returncode,err.read_text()[-600:]))
    [line]=[s for s in err.read_text().splitlines() if s.startswith('replayed ')]
    print(line,flush=True)
    row=dict(audit_script=sha(P(__file__)),protocol=sha(D/'REPLAY-PLAN.md'),source=sha(D/(mode+'.json')),
             build=b,line=line,extra=extra,opened=launch.fetch_logs(base,cache),**launch.readback(base/'out',c))
    row['result']=check_audit(mode,row,doc)
    rp.write(file,row)
if __name__=='__main__':
    assert __debug__ and sys.argv[1] in ('build','run','check')
    if sys.argv[1]=='build':
        build_audit(P(sys.argv[2]).resolve())
    else:
        mode=sys.argv[2]
        assert mode in CHANNELS
        file=D/('replay-'+mode+'.json')
        doc=read(D/(mode+'.json'))
        if sys.argv[1]=='run':replay(mode,doc,file)
        row=read(file)
        assert row['result']==check_audit(mode,row,doc)
        print(mode,row['result'])
