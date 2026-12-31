"""Read the paired stream outputs through the pinned wgraph import and vc_object_store."""
from pathlib import Path as P
import argparse,contextlib,hashlib,io,json,shutil,uuid
import numpy as np
from verify import experiment,rp,sha,read,require,PROFILE,TILES
from vesuvius import wgraph
from vesuvius.neural_tracing.fiber_trace_3d import fiber_stream_import as importer
from vesuvius.neural_tracing.tracers.shared.annotations.fiber_store import read_polylines,fiber_volume
from vesuvius.neural_tracing.tracers.shared.annotations.open_data import open_data_volume

def binary(v):
    return json.dumps(v,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
def digest(obj):return hashlib.sha256(binary(obj)).hexdigest()
def file_githash(p):
    data=P(p).read_bytes()
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
def origin(site,profile):
    catalog=read(rp.HERE/'ct-files.json')
    locator=catalog['source']
    sample,volume,voxel,url=open_data_volume(locator)
    require((sample,volume,voxel)==('PHercParis4','20260411134726',2.4),'frame')
    return dict(pin=rp.PIN,seed=TILES[profile][site],profile=profile,volume=volume,
                prediction=read(rp.HERE/'source.json')['manifest'],ct_locator=url)
def adapter(row,rec,source,dest):
    # The native paired harness omits the Python launcher's run.json.
    # Write a separate, explicitly bench-scoped identity, never a resumable run.
    profile=rec['profile']
    data=origin(row['site'],profile)
    stream=dict(row['read']['config'],ct_locator=data['ct_locator'])
    setup=dict(stream=stream,harness=data,template_sha256=sha(rp.HERE/'paris4-trace.template.txt'))
    require(row['mode']=='main' and not row['probe'] and row['workers']==1,'only main timing')
    manifest=dict(identity='paired-replay-'+digest(setup),config=setup,policy='import-only',
                  output_schema='fiber-stream-attributes-v2',coordinates='base voxels',
                  decision_base=stream['decision_base'])
    (dest/'tiles').mkdir(parents=True,exist_ok=False)
    for name,h in row['pages'].items():
        copy_to=dest/'tiles'/name
        shutil.copyfile(source/'tiles'/name,copy_to)
        require(sha(copy_to)==h,'page')
    shutil.copyfile(source/'summary.json',dest/'summary.json')
    require(read(dest/'summary.json')==row['summary'],'summary')
    rp.write(dest/'run.json',manifest)
    return manifest,data['volume']
def examine(row,rec,source,dest):
    manifest,volume=adapter(row,rec,source,dest)
    ns=uuid.uuid5(uuid.NAMESPACE_URL,manifest['identity'])
    store=dest/'fibers.vcobj'
    require(importer.is_stream_tiles(dest/'tiles'),'stream tags')
    options=dict(source=str(dest/'tiles'),volume=volume,output=str(store),workers=1)
    if rec['profile']=='long':options['z_range']=[19000,21000]
    with contextlib.redirect_stdout(io.StringIO()):
        info=wgraph.run_stage('import',options)
    require(info['whole_fibers'] and volume==fiber_volume(store),'missing frame')
    require(info['fibers']==info['source_fibers']==row['read']['records'],'fibers')
    require(info['points']==row['read']['vertices'],'vertices')
    import msgpack
    from numcodecs import Zstd
    original={}
    for f in (dest/'tiles').glob('*.msgpack.zst'):
        payload=msgpack.unpackb(Zstd().decode(f.read_bytes()),raw=False)
        for t in payload['pieces']:
            identifier=str(uuid.uuid5(ns,'fiber:'+str(t['id'])))
            require(identifier not in original,'duplicate fiber')
            original[identifier]=t
    require(len(original)==info['fibers'],'source count')
    items=read_polylines(store,raw=True)
    require(len(items)==len(original),'readback count')
    data={}
    for r,xyz in items:
        key=r['id']
        o=original.pop(key)
        require(r['family']=='unknown','family')
        pts=np.ascontiguousarray(xyz,dtype='<f8')
        require(pts.shape==(r['point_count'],3) and np.isfinite(pts).all(),'shape')
        require(np.array_equal(np.asarray(o['points_base'],dtype='<f8'),pts),'coordinate drift')
        meta={k:o[k] for k in ('id','links','reasons','seed_base','seed_direction','fiber_attributes')}
        require(all(r['meta'][k]==v for k,v in meta.items()),'changed fiber attributes')
        require(r['meta']['coordinates']==dict(volume_uuid=volume,scale_factor=1),'geometry scale')
        data[key]=dict(xyz=hashlib.sha256(pts.tobytes()).hexdigest(),record=digest(meta))
    require(not original,'unconsumed source fibers')
    return dict(frame=volume,fibers=info['fibers'],vertices=info['points'],packed=row['pages'],
                z_range=info.get('z_range'),geometry_and_attributes=digest(data),namespace=manifest['identity'])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trial',type=P,help='native replay directory with observations.json')
    p.add_argument('--output',type=P,required=True,help='new empty working path')
    args=p.parse_args()
    d=args.trial.resolve()
    rec=read(d/'observations.json')
    pairs=experiment(rec,folder=d)
    root=args.output.resolve()
    root.mkdir(exist_ok=False,parents=True)
    evidence=dict(profile=rec['profile'],pin=rec['pin'],driver=sha(P(__file__)),observation=sha(d/'observations.json'),
        importer=file_githash(importer.__file__),wgraph=file_githash(wgraph.__file__),sites={},complete=False)
    for site,batch in pairs.items():
        result={}
        for v in ['reference','candidate']:
            row=next(t for t in batch if t['version']==v and t['mode']=='main' and t['workers']==1 and not t['probe'])
            result[v]=dict(part=row['part'],record=examine(row,rec,d/row['part'],root/site/v))
        require(result['reference']['record']==result['candidate']['record'],'round trip')
        evidence['sites'][site]=result
        print(site,result['candidate']['record']['vertices'],'points verified',flush=True)
    evidence['complete']=True
    rp.write(root/'imported.json',evidence)
if __name__=='__main__':main()
