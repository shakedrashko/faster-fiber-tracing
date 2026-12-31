"""Check that corrupted 64-tile records fail instead of passing the arithmetic checks."""
from run_region import *
import copy,report,overlap,shadow,searches

def reject(f,*args):
    try:f(*args)
    except (AssertionError,KeyError,ValueError):return
    raise RuntimeError('unexpected acceptance')
def test(mode):
    report.OUT=D/(mode+'.json')
    report.PROOF=D/('import-'+mode+'.json')
    doc=read(report.OUT)
    assert verify(doc)==doc['result']
    for change in ['tile','input','cycles','size','active','threshold','duration']:
        x=copy.deepcopy(doc)
        r=x['rows'][0]
        if change=='tile':r['by_tile'].popitem()
        elif change=='input':r['opened']['ct.zarr/2/0/0/0']=['volume']
        elif change=='cycles':x['rows'].reverse()
        elif change=='size':r['effective']['stream']['box_base_xyz'][0][0]+=1
        elif change=='active':r['summary']['peak_active_fibers']=41
        elif change=='threshold':r['effective']['trace']['sampling_window_voxels']+=1
        elif change=='duration':r['elapsed']=0
        reject(verify,x)
    g=read(D/('quality-'+mode+'.json'))
    assert report.summarize(doc,g)==g['result']
    group=g['observations']['cross']['paths']['1.0']
    next(iter(group.values()))['forward'][0]*=1.05
    reject(report.summarize,doc,g)
    audit=read(D/('replay-'+mode+'.json'))
    assert shadow.check_audit(mode,audit,doc)==audit['result']
    audit['line']='replayed 0 0 0 0 0 0 0'
    reject(shadow.check_audit,mode,audit,doc)
if __name__=='__main__':
    assert __debug__
    for mode in CHANNELS:test(mode)
    d=read(D/'overlap.json')
    assert overlap.assess(d)==d['result']
    d['rows'][2]['cpus']=d['rows'][3]['cpus']
    reject(overlap.assess,d)
    s=read(D/'searches.json')
    assert searches.summarize(s)==s['result']
    bad=copy.deepcopy(s)
    bad['observations']['capped_upstream'].pop('1-1')
    reject(searches.summarize,bad)
    bad=copy.deepcopy(s)
    bad['observations']['capped_patched']['1-0']['crossings'][0]['left']+=1
    reject(searches.summarize,bad)
    print('Rejected 21 changes to timing, configuration, input, output, replay and allocation records.')
