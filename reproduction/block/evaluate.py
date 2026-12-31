"""Recalculate the two-worker test in a local replay lab with the completed trial and source pages."""
from measure import *
import shutil,subprocess
sys.path.insert(0,str(D.parent/'sources'))
from repeat import copy
def main():
    assert D.name=='block' and (D.parent/'sheetnormal').exists()
    file=default_file('two')
    session=D/file.stem
    src=session/'observations.json'
    report=read(src)
    assert report['complete'] and len(report['rows'])==8 and report['driver']==sha(D/'launch.py')
    copy(src,file,sha(src))
    build=D/'modules/build.json'
    copy(build,D/'build.json',sha(build))
    for i,r in enumerate(report['rows']):
        assert r['part']=='job-%02d'%i
        for name,h in r['pages'].items():
            assert re.fullmatch(r'\d+_\d+_\d+\.msgpack\.zst',name)
            copy(session/r['part']/'out/tiles'/name,D/'pages'/file.stem/r['part']/name,h)
    check(file,raw=D/'pages'/file.stem)
    out=D/'readback'/('import-'+file.name)
    out.parent.mkdir(exist_ok=True)
    for script,args in [('read_stage.py',[session,out]),('geometry.py',[]),('crossings.py',[]),('review.py',['--write'])]:
        subprocess.run([sys.executable,'-B',D/script,*args],check=True)
if __name__=='__main__':
    assert __debug__
    main()
