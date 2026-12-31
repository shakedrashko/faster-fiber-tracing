"""Make an isolated local 64-tile cache for the recorded input set."""
from run_region import *
import argparse,concurrent.futures
sys.path.insert(0,str(BASE/'sources'))
import repeat as rep
def stage(mode,fetch,cache,manifest):
    assert (BASE/'sheetnormal').is_dir() and mode in CHANNELS
    given=read(manifest)
    assert given['mode']==mode and given['complete']
    assert all(given['pins'][k]==v for k,v in pin().items() if k!='bridge.json')
    add=given['extra']
    before=read(PRIOR)['objects']
    data=inventory(add)
    original=m.volume()[0]
    assert set(before)==set(original)
    extra=D/'extra.json'
    if extra.exists():
        assert all(add.get(k)==v for k,v in read(extra).items()),'use a fresh group with a separate input folder'
    if add:rp.write(extra,add)
    for parent in sorted({(INPUT/k).parent for k in data}):
        assert parent.is_relative_to(INPUT) and parent.resolve()==parent
        parent.mkdir(exist_ok=True,parents=True)
    def put(k):
        f=INPUT/k
        assert f.resolve()==f and f.is_relative_to(INPUT)
        rec=data[k]
        if f.exists():
            assert f.stat().st_size==rec['bytes'] and sha(f)==rec['sha256'],k
            return
        prev=BASE/'block/input'
        other=next((p for p in [prev,*cache] if (p/k).is_file()),None)
        assert other or fetch,'missing input '+k
        u=original[k] if k in before else url(k)
        assert u.startswith(S3)
        rep.get((k,u,rec),INPUT,other)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(put,sorted(data)))
    assert set(data)=={p.relative_to(INPUT).as_posix() for p in INPUT.rglob('*') if p.is_file()}
    print('Verified',len(data),'files totaling',sum(v['bytes'] for v in data.values()),'bytes')
if __name__=='__main__':
    assert __debug__
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('manifest',type=P,help='Path to the saved limited.json or base.json in the package')
    a.add_argument('--cache',action='append',type=P,default=[])
    a.add_argument('--fetch',action='store_true',help='Download missing objects from the public bucket')
    q=a.parse_args()
    stage(read(q.manifest)['mode'],q.fetch,[p.resolve() for p in q.cache],q.manifest)
