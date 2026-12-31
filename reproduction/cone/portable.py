"""Recompile just the tracer translation unit. Link with the checked experiment's objects."""
from pathlib import Path as P
import sys,subprocess,os,json,hashlib,shlex,time
import generate
D=P(__file__).resolve().parent
W=D.parent/'sheetnormal/work'
BASE=W/'release'
VC=P('volume-cartographer/core/src/fiber_tracer/FiberTrace.cpp')
def run(argv,cwd=BASE,**kwargs):
    return subprocess.run(list(map(str,argv)),cwd=cwd,check=True,timeout=2400,**kwargs)
def build(villa):
    assert __debug__ and D.name=='cone' and W.is_dir()
    assert generate.sha(W.parent/'code/checks.json')=='8ec85fbb415d82602c813ef52fe512ca556fa90dcc4a1104a7b8b3ea1bb6f5f1'
    dest=D/'build'
    original=villa/VC
    starting=W/'patched'/VC
    generate.generate(original,starting,dest)
    oc=[j for j in json.loads((BASE/'compile_commands.json').read_bytes()) if j['file']==str(starting)]
    assert len(oc)==1
    cc=shlex.split(oc[0]['command'])
    assert P(cc[0]).name in ('c++','g++') and cc[-1]==str(starting) and cc.count('-o')==1
    obj=cc[cc.index('-o')+1]
    assert obj.startswith('CMakeFiles/candidate.dir/') and obj.endswith('FiberTrace.cpp.o')
    hashes={}
    for unit,mode in [('TestCones','probe'),('FiberTrace','plain')]:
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
            hashes[binary.name]=generate.sha(binary)
            print(binary.name,hashes[binary.name],flush=True)
    stamps={p.name:generate.sha(p) for p in [D/'PLAN.md',D/'generate.py',D/'validate.inc',P(__file__),*dest.glob('*.cpp'),*dest.glob('*.patch')]}
    (dest/'build.json').write_text(json.dumps(dict(source=stamps,binaries=hashes),indent=1,sort_keys=True)+'\n')
    expected=json.loads((D.parent/'sources/cone-build.json').read_bytes())['source']
    for key in expected.keys()-{'compile_cone.py'}:
        p=dest/key if key.endswith(('.cpp','.patch')) else D/key
        assert generate.sha(p)==expected[key],key
if __name__=='__main__':build(P(sys.argv[1]).resolve())
