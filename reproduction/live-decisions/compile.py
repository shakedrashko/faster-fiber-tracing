"""Recompile just the tracer translation unit. Link with the checked experiment's objects."""
from pathlib import Path as P
import sys,subprocess,os,json,hashlib,shlex,time
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def insert(original,base,dest):
    assert sha(original)=='ad3b61b24fa6c3f5669acb30f8d150ce0897986239882c31d20c940e474b71ae'
    assert sha(base)=='f97b1ede8be40530f293856004a3770a672320cad2db804815f03d9ee28da30c'
    orig=original.read_text()
    patched=base.read_text()
    start='[[nodiscard]] const std::vector<CandidateScore>& scoreCandidateTasks('
    stop='[[nodiscard]] float tracePointToPlaneSigned('
    count='        field.sampleCandidateChannels(positions, directions, true, false,'
    target='                evaluatedChildCandidates = scoringScratch.tasks.size();'
    assert orig.count(start)==patched.count(start)==1 and orig.count(stop)==1
    assert patched.count(target)==patched.count(count)==1
    whole=orig[orig.index(start):orig.index(stop)]
    assert whole.count('scoreCandidateTasks')==1
    new=patched.replace(start,whole.replace('scoreCandidateTasks','scoreOriginalTasks')+start)
    tag='bool scoreBoundedFrontier('
    assert new.count(tag)==1
    new=new.replace(tag,'std::atomic<size_t> pairedDense{};\n'+tag)
    new=new.replace(count,'        pairedDense+=positions.size();\n'+count)
    new=new.replace(target,(D/'validate.inc').read_text()+'\n'+target)
    dest.mkdir(exist_ok=True)
    path=dest/'Paired.cpp'
    if path.exists():assert path.read_text()==new
    else:path.write_text(new)

D=P(__file__).resolve().parent
W=D.parent/'sheetnormal/work'
BASE=W/'release'
VC=P('volume-cartographer/core/src/fiber_tracer/FiberTrace.cpp')
def run(argv,cwd=BASE,**kwargs):
    return subprocess.run(list(map(str,argv)),cwd=cwd,check=True,timeout=2400,**kwargs)
def build(villa):
    assert __debug__ and D.name=='live-decisions' and W.is_dir()
    assert sha(W.parent/'code/checks.json')=='8ec85fbb415d82602c813ef52fe512ca556fa90dcc4a1104a7b8b3ea1bb6f5f1'
    dest=D/'build'
    original=villa/VC
    starting=W/'patched'/VC
    insert(original,starting,dest)
    oc=[j for j in json.loads((BASE/'compile_commands.json').read_bytes()) if j['file']==str(starting)]
    assert len(oc)==1
    cc=shlex.split(oc[0]['command'])
    assert P(cc[0]).name in ('c++','g++') and cc[-1]==str(starting) and cc.count('-o')==1
    obj=cc[cc.index('-o')+1]
    assert obj.startswith('CMakeFiles/candidate.dir/') and obj.endswith('FiberTrace.cpp.o')
    hashes={}
    for unit,mode in [('Paired','probe')]:
        src=dest/(unit+'.cpp')
        output=dest/(unit+'.o')
        recipe=cc.copy()
        recipe[-1]=str(src)
        recipe[recipe.index('-o')+1]=str(output)
        print('compile',unit,flush=True)
        if not output.is_file() or output.stat().st_mtime_ns<src.stat().st_mtime_ns:run(recipe)
        targets=['small'] if mode=='probe' else ['small','long']
        for kind in targets:
            tgt=kind+'_candidate_'+mode
            commands=run(['ninja','-t','commands',tgt],stdout=subprocess.PIPE,text=True).stdout
            last=commands.strip().splitlines()[-1]
            c=shlex.split(last)
            assert c[0:3]==[':','&&',cc[0]] and c[-2:]==['&&',':'] and c.count(obj)==1
            link=c[2:-2]
            assert link[link.index('-o')+1]==tgt
            link[link.index(obj)]=str(output)
            binary=dest/(kind+'_'+unit)
            link[link.index('-o')+1]=str(binary)
            run(link)
            hashes[binary.name]=sha(binary)
            print(binary.name,hashes[binary.name],flush=True)
    stamps={p.name:sha(p) for p in [D/'PLAN.md',D/'validate.inc',P(__file__),*dest.glob('*.cpp')]}
    (dest/'build.json').write_text(json.dumps(dict(source=stamps,binaries=hashes),indent=1,sort_keys=True)+'\n')
if __name__=='__main__':build(P(sys.argv[1]).resolve())
