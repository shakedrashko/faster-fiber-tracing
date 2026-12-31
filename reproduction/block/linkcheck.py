"""Link an optional sparse-read counter into the two locally compiled VC3D extensions.
The existing CMake build and all of its outputs remain untouched.
"""
from inventory_block import *
import tempfile,subprocess,shlex,shutil
B=D.parent/'entrypoint/build'
OUT=D/'modules'
def cmd(a):
    return subprocess.run(list(map(str,a)),cwd=B,check=True,text=True,stdout=subprocess.PIPE).stdout
def linkline(file):
    target=file.relative_to(B)
    lines=cmd(['ninja','-t','commands',target])
    matches=[]
    for line in lines.splitlines():
        for seg in line.split(' && '):
            args=shlex.split(seg)
            if '-o' in args and args[args.index('-o')+1]==str(target) and '-shared' in args:
                matches.append(args)
    a,=matches
    require(a[0] in ('/usr/bin/c++','/usr/bin/g++','c++','g++') and not any(x in a for x in ('|',';','>','<')),'link configuration')
    return [x for x in a if not x.startswith('-Wl,--dependency-file=')]
def flags(a,out):
    n=a.index('-o')
    return a[:n+1]+[str(out)]+a[n+2:]
def build():
    from inventory_block import volume
    volume()
    OUT.mkdir(parents=True,exist_ok=True)
    results={}
    base=rp.HERE/'audit.cpp'
    for mod,names in [('volume',['base']),('fiber_trace',['candidate','reference'])]:
        raw=base.read_text().split('extern "C" int __real_main(')[0]
        assert raw.count('"input-keys.tsv"')==1
        raw=raw.replace('"input-keys.tsv"','"'+mod+'.tsv"')
        raw+='\nnamespace { struct FinalReport { ~FinalReport() { reportInputs("."); } } report; }\n'
        c=OUT/(mod+'.cpp');c.write_text(raw)
        obj=c.with_suffix('.o')
        cmd(['c++','-std=c++23','-fPIC','-fvisibility=hidden','-O3','-DNDEBUG','-c',c,'-o',obj])
        for tag in names:
            old,=(B/tag/'python/vc').glob(mod+'.*.so')
            line=linkline(old)
            probe=OUT/tag/'python/vc'/old.name
            probe.parent.mkdir(exist_ok=True,parents=True)
            with tempfile.TemporaryDirectory(dir=OUT) as tmp:
                test=P(tmp)/old.name
                cmd(flags(line,test))
                require(sha(test)==sha(old),'untouched link differs')
            cmd(flags(line,probe)+[obj,'-Wl,--wrap=open','-Wl,--wrap=open64'])
            require(sha(probe)!=sha(old),'link ineffective')
            if tag=='base':
                for t in ['candidate','reference']:
                    f=OUT/t/'python/vc'/old.name
                    f.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(probe,f)
            results[tag]=dict(original=sha(old),checked=sha(probe),counter=sha(c))
            print(tag,results[tag],flush=True)
    rp.write(OUT/'build.json',dict(library=results,pins={p.name:sha(p) for p in [P(__file__),base,D/'inventory_block.py']}))
if __name__=='__main__':
    require(__debug__,'assertions')
    build()
