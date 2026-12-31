"""Verify the reproduction archive, compare recorded identities and recompute summaries. Offline."""
from pathlib import Path as P
import hashlib,math,json,re,sys,subprocess,os
BASE=P(__file__).resolve().parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def files():
    labels={}
    for s in (BASE/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        h,k=s.split('  ',1)
        assert re.fullmatch(r'[0-9a-f]{64}',h) and k not in labels and '..' not in k
        item=BASE/k
        assert not item.is_symlink() and item.resolve()==item and item.is_relative_to(BASE)
        assert sha(item)==h,k
        labels[k]=h
    actual={p.relative_to(BASE).as_posix() for p in BASE.rglob('*') if p.is_file()
              and '__pycache__' not in p.parts and p.name not in ('.DS_Store','Thumbs.db')}
    assert actual==set(labels)|{'SHA256SUMS'},sorted(actual^set(labels)^{'SHA256SUMS'})
    print('Archive files verified:',len(actual))
def launch(*args,structured=False):
    proc=subprocess.run([sys.executable,'-B',*args],cwd=BASE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                        env={**os.environ,'PYTHONUTF8':'1'},timeout=240)
    if proc.returncode:
        print(proc.stdout.decode('utf8','replace')[-1200:],proc.stderr.decode('utf8','replace')[-1200:])
        proc.check_returncode()
    if structured:return json.loads(proc.stdout)
def verify_main():
    s=BASE/'sheetnormal'
    launch('sheetnormal/check.py')
    v=launch('sheetnormal/verify.py','--json',structured=True)
    orig=read(s/'summary.json')
    assert set(v)=={P(k).stem for k in orig}
    for k,t in orig.items():
        assert v[P(k).stem]=={a:y for a,y in t.items() if a!='import_verified'}
    assert launch('sheetnormal/stability.py','--json',structured=True)==read(s/'stability.json')
    assert launch('sheetnormal/crosscheck.py','--full','--json',structured=True)==read(s/'launch-summary.json')
    print('Paris 4 native and launcher records verified.')
def same(a,b):
    return math.isclose(a,b,rel_tol=1.e-12,abs_tol=1.e-13)
def check_geometry(doc):
    a=doc['analysis']
    assert set(a['totals'])==set(doc['sensitivity']['totals'])
    for dataset in (a,doc['sensitivity']):
        for name,v in dataset['totals'].items():
            rows=[x[name] for x in dataset['sites'].values()]
            assert v['exact_sequences']==sum(r['exact_sequence'] for r in rows)
            for key in ('ref_to_output','output_to_ref'):
                x=v[key]
                sums=[sum(r[key][j] for r in rows) for j in range(4)]
                assert all(same(b,c) for b,c in zip(sums,[x['length_base']]+x['gap_by_threshold']))
                assert 0<=sums[3]<=sums[2]<=sums[1]<=sums[0]
                for i,part in enumerate(x['fraction']):
                    assert (same(part,sums[i+1]/sums[0]) if sums[0] else part is None)
def six():
    s=BASE/'sources'
    launch('sources/repeat.py','check')
    d=launch('sources/audit.py','--tests','--json',structured=True)
    assert read(s/'comparison.json')==d
    geom=read(s/'geometry.json')
    assert geom['measure']==d['measured'] and geom['algorithm']==sha(s/'shape.py')
    check_geometry(geom)
    assert len(geom['analysis']['sites'])==12
    for k in ('bounded','deferred'):
        assert geom['analysis']['totals'][k]['exact_sequences']==12 and d['by_method'][k]['pages']==96
    print('Six further scans: 180 trials, 10 rebuilt comparisons, 96 matched pages per candidate.')
    for key in ('wall','cpu'):
        best=d['fastest_exact_sum'][key]
        t=d['totals']
        print(key,'bounded vs public default %.3fx'%(t['base'][key]/t['bounded'][key]),
              'vs fastest exact public %.3fx'%(t[best][key]/t['bounded'][key]),'public method:',best)
def concurrent():
    s=BASE/'live-decisions'
    d=read(s/'geometry.json')
    paths=sorted((s/'reports').glob('*.json'))
    assert len(paths)==2
    for path in paths:
        v=launch('live-decisions/run.py',path,structured=True)
        if path.name.startswith('small'):
            assert v['east']['replayed'][4]==2851
        else:
            assert v==d['timings'] and sha(path)==d['pins'][path.name]
            assert sum(row['replayed'][4] for row in v.values())==128435
            for key in ('wall','cpu'):
                q=d['ratios'][key]
                for name in ('reference','candidate'):
                    assert same(q[name],sum(row[name][key] for row in v.values()))
                assert same(q['speed'],q['reference']/q['candidate'])
    for row in d['geometry'].values():
        x=row['comparisons']['totals']['other']
        u=x['ref_to_output'];v=x['output_to_ref']
        for j,r in enumerate(row['symmetric']):
            assert same(r,(u['gap_by_threshold'][j]+v['gap_by_threshold'][j])/(u['length_base']+v['length_base']))
    print('Two workers: 128,435 winning choices checked, %.3fx wall.'%d['ratios']['wall']['speed'])
def long_control():
    s=BASE/'long-controls'
    f,=(s/'reports').glob('long-controls-*.json')
    x=launch('long-controls/long_modes.py',f,structured=True)
    assert read(s/'timings.json')==x
    assert x['bounded']['equal']
    for k in ['short','long']:
        d=read(s/(k+'-geometry.json'));check_geometry(d)
        assert d['inputs']['shape.py']==sha(BASE/'sources/shape.py') and d['inputs']['arcs.py']==sha(s/'arcs.py')
        if k=='long':assert d['inputs'][f.name]==sha(f)
    print('Long workload: identities and alternative search options checked.')
if __name__=='__main__':
    if not __debug__:raise SystemExit('Run with assertions enabled')
    files()
    verify_main()
    concurrent()
    long_control()
    six()
    print('Saved observations are consistent. A new native experiment requires the external sources and inputs.')
