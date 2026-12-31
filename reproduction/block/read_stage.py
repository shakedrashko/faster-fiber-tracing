"""Import all eight tiles per job. Only the CT locator is adapted in a private copy.
The upstream reader requires an open-data locator for the frame, not a cache path.
A second pass checks every vertex and provenance field against the native page.
"""
from pathlib import Path as P
import argparse,contextlib,hashlib,io,json,shutil,tempfile,uuid,math
import numpy as np
import msgpack
from numcodecs import Zstd
from vesuvius import wgraph
from vesuvius.neural_tracing.fiber_trace_3d import fiber_stream_import as importer
from vesuvius.neural_tracing.tracers.shared.annotations import fiber_store,open_data

LOCATOR='https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHercParis4/volumes/20260411134726-2.400um-0.2m-78keV-masked.zarr'
PIN='521da2e0150349d3cbff46c549b5cec9ed479a37'
EXPECTED=dict(wgraph='9327fdc74831f7a5efb94b18dcae580ea0884619',
              fiber_stream_import='de1388d9387450cee4e4d6f75b3487bdc1aceff1',
              fiber_store='be7e47e9c2da163242502a2c1e909afbc9bf5992',
              open_data='bb1f7de550e07971999a7194a0f627452bc1201a')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def wire(o):return json.dumps(o,sort_keys=True,allow_nan=False,separators=(',',':')).encode()
def digest(o):return hashlib.sha256(wire(o)).hexdigest()
def source_id(m):
    raw=P(m.__file__).read_bytes()
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def inspect(root,row,tmp):
    src=root/row['part']/'out'
    assert row['probe'] and row['opened'] and len(row['pages'])==8
    run=read(src/'run.json')
    assert row['summary']==read(src/'summary.json') and row['summary']['complete']
    assert run['identity']==row['identity'] and run['output_schema']=='fiber-stream-attributes-v2'
    cfg=run['config']
    local=P(cfg['stream']['ct_locator'])
    assert local.resolve()==(root.parent/'input'/'ct.zarr').resolve()
    assert open_data.open_data_volume(str(local)) is None
    assert set(row['pages'])=={p.name for p in (src/'tiles').glob('*.msgpack.zst')}
    ns=uuid.uuid5(uuid.NAMESPACE_URL,run['identity'])
    sample,volume,size,url=open_data.open_data_volume(LOCATOR)
    assert (sample,volume,size,url)==('PHercParis4','20260411134726',2.4,LOCATOR)
    expected={}
    rawhash=sha(src/'run.json')
    (tmp/'tiles').mkdir()
    cfg['stream']['ct_locator']=url
    (tmp/'run.json').write_bytes(wire(run))
    shutil.copyfile(src/'summary.json',tmp/'summary.json')
    sc=0
    counts=dict(internal=0,external=0,both=0)
    for k,h in sorted(row['pages'].items()):
        assert P(k).name==k
        path=tmp/'tiles'/k
        shutil.copyfile(src/'tiles'/k,path)
        assert sha(path)==h
        page=msgpack.unpackb(Zstd().decode(path.read_bytes()),raw=False)
        assert len(page['pieces'])==row['by_tile'][k]
        for w in page['pieces']:
            key=str(uuid.uuid5(ns,'fiber:'+str(w['id'])))
            assert key not in expected
            expected[key]=w
            sides={tuple(int(t//512) for t in pt) for pt in w['points_base']}
            inside=sides.intersection(map(tuple,cfg['keys_xyz']))
            if len(sides)>1:
                sc+=1
                internal=len(inside)>1
                external=len(inside)<len(sides)
                assert internal or external
                counts['both' if internal and external else 'internal' if internal else 'external']+=1
    assert len(expected)==row['pieces'] and sc==row['crossing']==sum(counts.values())
    assert importer.is_stream_tiles(tmp/'tiles')
    obj=tmp/'fibers.vcobj'
    with contextlib.redirect_stdout(io.StringIO()):
        info=wgraph.run_stage('import',dict(source=str(tmp/'tiles'),output=str(obj),
                              volume=volume,workers=1))
    assert info['whole_fibers'] and info['fibers']==info['source_fibers']==row['pieces']
    assert info['points']==row['points'] and fiber_store.fiber_volume(obj)==volume
    loaded=fiber_store.read_polylines(obj,raw=True)
    assert len(loaded)==info['fibers']
    decoded={}
    length=0.;npoints=0
    for rowmeta,xyz in loaded:
        key=rowmeta['id'];w=expected.pop(key)
        pts=np.ascontiguousarray(xyz,dtype='<f8')
        assert pts.shape==(rowmeta['point_count'],3) and np.isfinite(pts).all()
        assert np.array_equal(pts,np.asarray(w['points_base'],dtype='<f8'))
        length+=float(np.linalg.norm(np.diff(pts,axis=0),axis=1).sum())
        npoints+=len(pts)
        assert rowmeta['family']=='unknown'
        attrs={k:w[k] for k in ('id','links','reasons','seed_base','seed_direction','fiber_attributes')}
        assert all(rowmeta['meta'][k]==v for k,v in attrs.items())
        assert rowmeta['meta']['coordinates']==dict(volume_uuid=volume,scale_factor=1)
        decoded[key]=dict(points=hashlib.sha256(pts.tobytes()).hexdigest(),attributes=digest(attrs))
    assert not expected and math.isclose(length,row['length'],rel_tol=1.e-9) and npoints==row['points']
    assert sha(src/'run.json')==rawhash
    return dict(job=row['part'],method=row['method'],cycle=row['cycle'],key=run['identity'],
                run_sha=rawhash,locator_copy_sha=sha(tmp/'run.json'),page_set=digest(row['pages']),
                fibers=info['fibers'],points=npoints,crossings=counts,length=length,
                records=digest(decoded),frame=volume)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('trial',type=P)
    ap.add_argument('output',type=P)
    ap.add_argument('--partial',action='store_true')
    args=ap.parse_args()
    root=args.trial.resolve()
    mods={P(m.__file__).stem:source_id(m) for m in (wgraph,importer,fiber_store,open_data)}
    assert mods==EXPECTED
    path=root/'observations.json'
    body=path.read_bytes()
    rec=json.loads(body)
    assert rec['rows'] and rec['profile'] in ('two','one') and (args.partial or rec['complete'])
    assert rec['driver']==sha(root.parent/'launch.py')
    assert rec['pins']['guard.json']==sha(root.parent/'guard.json')
    src=read(root.parent/'guard.json')['objects']
    assert all(sha(root.parent/'input'/k)==v['sha256'] for k,v in src.items() if k.startswith('ct.zarr/'))
    result=dict(pin=PIN,source=hashlib.sha256(body).hexdigest(),modules=mods,
        script=sha(P(__file__)),locator=LOCATOR,complete=rec['complete'],rows=[])
    for i,row in enumerate(rec['rows']):
        assert row['part']=='job-%02d'%i and set(row['opened'])<=set(src)
        with tempfile.TemporaryDirectory() as tmp:
            report=inspect(root,row,P(tmp))
        result['rows'].append(report)
        print(report['job'],report['method'],report['fibers'],report['points'],report['crossings'],flush=True)
    tmp=args.output.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,sort_keys=True,allow_nan=False,indent=1)+'\n')
    tmp.replace(args.output)
if __name__=='__main__':
    assert __debug__
    main()
