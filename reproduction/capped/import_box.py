"""Use the pinned wgraph import and reread every point in the four paired commands."""
from connected import *
import read_stage as rs
import tempfile

def run_import():
    doc=read(OUT)
    assert doc['result']==verify(doc)
    launch.valid()
    mods={P(m.__file__).stem:rs.source_id(m) for m in (rs.wgraph,rs.importer,rs.fiber_store,rs.open_data)}
    assert mods==rs.EXPECTED
    base=ROOT/'block'/doc['group']
    result=dict(source=sha(OUT),script=sha(P(__file__)),checker=sha(ROOT/'block/read_stage.py'),
                modules=mods,pin=rs.PIN,locator=rs.LOCATOR,rows=[])
    for i,row in enumerate(doc['rows']):
        with tempfile.TemporaryDirectory() as tmp:
            info=rs.inspect(base,dict(row,cycle=i//2),P(tmp))
        assert info['page_set']==measure.digest(row['pages']) and info['key']==row['identity']
        result['rows'].append(info)
        print(info['job'],info['method'],info['fibers'],info['points'],info['crossings'],flush=True)
    rp.write(D/'roundtrip.json',result)

if __name__=='__main__':
    assert __debug__ and len(sys.argv)==1
    run_import()
