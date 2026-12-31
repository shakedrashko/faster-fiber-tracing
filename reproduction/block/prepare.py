"""Stage the connected-box replay, verify a cached fixture or retrieve matching public blocks."""
from measure import *
import subprocess,concurrent.futures
sys.path.insert(0,str(D.parent/'sources'))
import repeat as rep
NAMES=('PLAN.md','PAD.md','TAIL.md','inventory_block.py','inventory_dense.py','inventory_tail.py',
       'support.json','dense.json','tail.json','guard.json','inventory_guard.py','GUARD.md','launch.py','linkcheck.py','read_stage.py',
       'measure.py','geometry.py','review.py','prepare.py','evaluate.py','crossings.py','CROSSINGS.md','plot.py')
def copy(src,dest):rep.copy(src,dest,sha(src))
def stage(lab,villa=None):
    assert lab.resolve()==lab and not lab.is_relative_to(D.parent) and not D.parent.is_relative_to(lab)
    assert not (lab/'sheet-normal').exists()
    # Stages the common verifier / native build recipe, without any remote requests.
    rep.stage(lab)
    for k in ('shape.py','audit.py'):copy(D.parent/'sources'/k,lab/'sources'/k)
    for k in ('compare_cli.py','CMakeLists.txt','source.json'):copy(ENTRY/k,lab/'entrypoint'/k)
    for k in NAMES:copy(D/k,lab/'block'/k)
    if villa is not None:
        assert subprocess.check_output(['git','-C',villa,'rev-parse','HEAD'],text=True).strip()==rp.PIN
        for name,h in read(ENTRY/'source.json')['files'].items():
            assert re.fullmatch('[A-Za-z0-9_/.-]+',name) and '..' not in name and name.startswith('volume-cartographer/')
            src=villa/name
            raw=src.read_bytes()
            assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==h
            copy(src,lab/'entrypoint'/'pinned'/name)
    print('Staged. Supply the pinned bindings and data before running the trace.')
def inputs(fetch,cache):
    assert (D.parent/'sheetnormal').exists() and D.name=='block'
    t=manifest()
    urls,_=volume()
    target=D/'input'
    for d in sorted({(target/k).parent for k in urls}):
        assert d.resolve()==d
        d.mkdir(parents=True,exist_ok=True)
    def put(k):
        u=urls[k];r=t[k]
        assert u.startswith(S3) and '..' not in k and re.fullmatch(r'(?:ct\.zarr|original)/[.0-9/a-z]+',k)
        if not fetch and not cache:assert (target/k).is_file(),k
        folder=None
        if cache:
            folder=next((p for p in cache if (p/k).is_file() and sha(p/k)==r['sha256']),None)
            assert folder,'no match in cache: '+k
        rep.get((k,u,r),target,folder)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        list(ex.map(put,sorted(t)))
    assert {p.relative_to(target).as_posix() for p in target.rglob('*') if p.is_file()}==set(t)
    print(len(t),'input files,',sum(v['bytes'] for v in t.values()),'bytes verified.')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage',type=P)
    p.add_argument('--villa',type=P)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--cache',type=P,action='append')
    g.add_argument('--fetch',action='store_true')
    a=p.parse_args()
    if a.stage:
        assert not a.cache and not a.fetch
        stage(a.stage.resolve(),a.villa.resolve() if a.villa else None)
    else:
        assert not a.villa
        inputs(a.fetch,[p.resolve() for p in a.cache] if a.cache else [])
if __name__=='__main__':
    assert __debug__
    main()
