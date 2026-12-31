"""Extend the standard-library checks to the connected workload with negative controls."""
from pathlib import Path as P
import subprocess,sys,json,tempfile,copy
import verify_previous as seven
ROOT=P(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'block'))
from measure import check,default_file,read
import review

def reject(fn):
    try:fn()
    except (AssertionError,RuntimeError,ValueError,KeyError):return
    raise RuntimeError('negative control was accepted')

def targeted_tests(folder,where,digest):
    report=read(ROOT/folder/'continuous-suite.json')
    patch=ROOT/where/'with-tests.patch'
    assert report['digest']==seven.sha(patch)==digest
    assert report['patch'].encode()==patch.read_bytes() and report['complete'] and report['errors']==[]
    assert report['pin']==read(ROOT/'sheetnormal/code/patch.json')['pin']
    counts={'prediction_channels':17,'trace3d':51}
    expected={(b,k) for b in ('reference','candidate') for k in counts}
    for r in report['rows']:
        expected.remove((r['branch'],r['key']))
        assert r['built'] and r['passed'] and r['log'].strip()=='%d test case(s) passed'%counts[r['key']]
        assert min(r['seconds'],r['build_s'])>0
    assert not expected
    print('Verified targeted test records against the included patch.')

def corrupted():
    path=default_file('two')
    original=read(path)
    geometry=ROOT/'block/geometry.json'
    observed=read(geometry)
    def trial_time(row):row['elapsed']=row['summary']['wall_seconds']*.5
    def config(row):row['effective']['trace']['lookahead_parent_cap']=9
    def method(row):row['method']='limited'
    def build(row):row['modules']['fiber_trace']='f'*64
    def order(row):row['cycle']=1
    def missing(row):row['opened']['ct.zarr/2/999/999/999']=['volume']
    def empty(row):row['opened']={}
    def tile(row):row['pages'].pop(next(iter(row['pages'])))
    with tempfile.TemporaryDirectory() as name:
        f=P(name)/'bad.json'
        check(path)
        for change in (trial_time,config,method,build,order,missing,empty,tile):
            bad=copy.deepcopy(original)
            change(bad['rows'][0])
            f.write_text(json.dumps(bad))
            reject(lambda:check(f))
        observed['scores']['cross_bounded']['runs']['1.0']['symmetric'][1]+=.05
        f.write_text(json.dumps(observed))
        reject(lambda:review.assess(path,f))
    print('Nine rejected changes to trial, input and geometry records.')

def main():
    seven.files()
    seven.verify_main()
    seven.concurrent()
    seven.long_control()
    seven.six()
    targeted_tests('block','sheetnormal/code','6fbeee5e1b76ee8543b6b1ab44dac63d8210d7abf91066b129577f1ab3ea0b3b')
    targeted_tests('capped','capped','7047e005c62adcf36ba3b055f3a545dbd27dbe70728d29e4d772f4322e150e2b')
    seven.launch('capped/pair.py','check','sources','sources/reports/transfer-6bee5412c136-640b9cef7c-measure.json')
    print('Six scans with public cap and window unchanged. Verified preserved pages and trial order.')
    seven.launch('capped/bridge.py','check')
    print('Verified the archived launch records for one extension on both search settings.')
    seven.launch('capped/long_time.py','check')
    print('Recomputed long capped command timing and output checks.')
    seven.launch('capped/connected.py','check')
    seven.launch('capped/box_quality.py','check')
    print('Checked the four additional capped commands, round trips and both geometry measures.')
    seven.launch('capped/paired.py','check')
    print('Checked the recorded same-state replay for capped tracing',read(ROOT/'capped/paired.json')['result'])
    seven.launch('block/review.py')
    r=read(ROOT/'block/results.json')
    print('Two-worker time ratios vs bounded', {m:round(d['command'],3) for m,d in r['ratios'].items()})
    print('Connected block meets the plan:',r['pass_plan'])
    seven.launch('scale/trial.py','check')
    seven.launch('scale/distances.py','check')
    print('Verified the full-search scheduling comparison.')
    for mode in ('limited','base'):
        seven.launch('region/run_region.py','check',mode)
        seven.launch('region/report.py','check',mode)
        seven.launch('region/shadow.py','check',mode)
    seven.launch('region/overlap.py','check')
    seven.launch('region/searches.py','check')
    seven.launch('region/controls.py')
    seven.launch('capped/full.py','check','sources','sources/reports/transfer-6bee5412c136-640b9cef7c-measure.json')
    print('Verified the integrated full search across the six other scrolls.')
    print('Verified the recorded 64-tile results and both same-state checks.')
    corrupted()
    print('Checked the saved records and their arithmetic. Use a new launch to test new traces.')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    main()
