"""Apply the extended bound within the already capped public search. Run in a staged lab."""
from pathlib import Path as P
import os,sys,hashlib,json,argparse,subprocess,shlex,time,statistics,math
D=P(__file__).resolve().parent
PATCH='7047e005c62adcf36ba3b055f3a545dbd27dbe70728d29e4d772f4322e150e2b'
REPORT='a5cd4fe307c6afe736c5ec9ecc5c2d3365dbc48fc965e42ad3a13e4b466ee3a9'
TRACE='1636974220a5cc95279b884918e76746225f30be79c5b332d478d2a36d22c3f2'
TX='src/fiber_tracer/FiberTrace.cpp'
CORE=P('volume-cartographer/core')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def run(dir,*args,**kw):
    return subprocess.run(list(map(str,args)),cwd=dir,check=True,timeout=2400,**kw)
def transfer(source):
    global tr
    assert sha(source/'transfer.py')=='640b9cef7c40e03ef9e501956517c83ae5ecc244d085c916c9f40ff725d480fd'
    sys.path.insert(0,str(source))
    import transfer as tr
    assert tr.D==source
    assert sha(tr.BASE/'code/checks.json')=='8ec85fbb415d82602c813ef52fe512ca556fa90dcc4a1104a7b8b3ea1bb6f5f1'
def build(villa):
    work=tr.BASE/'work'
    tree=work/'patched'/CORE
    cmake=work/'release'
    here=D/'build'
    here.mkdir(exist_ok=True)
    patch=D/'with-tests.patch'
    assert sha(patch)==PATCH
    q=read(tr.BASE/'code/patch.json')
    assert q['pin']==tr.rp.PIN=='521da2e0150349d3cbff46c549b5cec9ed479a37'
    (here/CORE).mkdir(parents=True,exist_ok=True)
    for k,h in q['source'].items():
        src=villa/CORE/k
        assert sha(src)==h
        dest=here/CORE/k
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(src.read_bytes())
    run(here,'git','apply','--include=volume-cartographer/core/src/*','--include=volume-cartographer/core/include/*',patch)
    for k,h in q['changed'].items():
        assert sha(tree/k)==h
        assert sha(here/CORE/k)==(TRACE if k==TX else h)
    [rule]=[a for a in read(cmake/'compile_commands.json') if a['file']==str(tree/TX)]
    cmd=shlex.split(rule['command'])
    assert cmd[0]=='/usr/bin/c++' and cmd[-1]==str(tree/TX) and cmd.count('-o')==1
    idx=cmd.index('-o')+1
    original=cmd[idx]
    assert original.startswith('CMakeFiles/candidate.dir/') and original.endswith('FiberTrace.cpp.o')
    obj=here/'tracer.o'
    cmd[idx]=str(obj)
    cmd[-1]=str(here/CORE/TX)
    run(cmake,*cmd)
    info={}
    # Reuse the corrected paired runner and all other objects from the same build.
    for mode in ('probe','plain'):
        target='small_candidate_'+mode
        raw=run(cmake,'ninja','-t','commands',target,text=True,stdout=subprocess.PIPE).stdout
        line=shlex.split(raw.strip().splitlines()[-1])
        assert line[:3]==[':','&&','/usr/bin/c++'] and line[-2:]==['&&',':'] and line.count(original)==1
        link=line[2:-2]
        assert link[link.index('-o')+1]==target
        link[link.index(original)]=str(obj)
        output=here/('extended_'+mode)
        link[link.index('-o')+1]=str(output)
        run(cmake,*link)
        info[output.name]=sha(output)
        r=tr.executable('limited',mode=='probe')
        info[r.name]=sha(r)
    report=dict(patch=PATCH,source=TRACE,driver=sha(P(__file__)),plan=sha(D/'PLAN.md'),binaries=info,object=sha(obj))
    tr.rp.write(here/'build.json',report)
    print(info,flush=True)
def schedule(j):
    order=['limited','extended']
    if j%2:order.reverse()
    for cycle in (-1,0,1):
        for key in (order if cycle<=0 else order[::-1]):yield key,cycle
def launch(folder,n,site,scan,zone,c,fields,version,cycle,programs):
    part='case-%03d'%n
    out=folder/part
    inputs=tr.D/'scratch'/scan
    audit=cycle<0
    exe=tr.executable('limited',audit) if version=='limited' else D/'build'/('extended_'+('probe' if audit else 'plain'))
    assert sha(exe)==programs[exe.name]
    cmd=[exe,'volume',zone,128,240,8,out,'mini-lazy',8,1,1,0,1]
    env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','GLIBC_TUNABLES':'glibc.malloc.tcache_count=65535'}
    start=time.monotonic()
    run(inputs,*cmd,env=env,stdout=subprocess.DEVNULL)
    dt=time.monotonic()-start
    row=dict(site=site,method='limited',version=version,part=part,cycle=cycle,elapsed=dt,
             summary=read(out/'summary.json'),read=read(out/'checked.json'),binary=sha(exe),
             pages={p.name:sha(p) for p in (out/'tiles').glob('*.msgpack.zst')})
    assert P(row['read']['config'].pop('ct_locator'))==inputs/'ct.zarr'
    if audit:
        row['opened']=sorted([[k,int(v)] for k,v in [line.split('\t') for line in (out/'input-keys.tsv').read_text().splitlines()]])
    assert not tr.validate(row,fields['scrolls'][scan],c)
    return row
def analyze(data,src,fields,cases,old):
    assert data['previous']==REPORT and data['inputs']==sha(src) and data['code']==tr.integrity()
    assert data['build']['driver']==sha(P(__file__)) and data['build']['plan']==sha(D/'PLAN.md')
    assert data['build']['patch']==PATCH and data['build']['source']==TRACE
    assert len(data['rows'])==72 and len(cases)==12
    binaries=data['build']['binaries']
    result={}
    ident=0
    for j,(key,(scan,zone,c)) in enumerate(sorted(cases.items())):
        anchors=[a for a in old['rows'] if a['method']=='limited' and a['site']==key]
        assert len(anchors)==3 and all(tr.sig(a)==tr.sig(anchors[0]) for a in anchors)
        base=next(a for a in old['rows'] if a['method']=='base' and a['site']==key)
        ref=anchors[0]
        assert ref['cycle']==-1
        ident+=sum(v==base['pages'][k] for k,v in ref['pages'].items())
        for ix,(variant,cycle) in enumerate(schedule(j)):
            row=data['rows'][6*j+ix]
            assert (row['site'],row['method'],row['version'],row['cycle'])==(key,'limited',variant,cycle)
            assert row['part']=='case-%03d'%(6*j+ix)
            name=('small_reference' if variant=='limited' else 'extended')+('_probe' if cycle<0 else '_plain')
            assert row['binary']==binaries[name]
            assert not tr.validate(row,fields['scrolls'][scan],c)
            assert tr.sig(row)==tr.sig(ref),(key,variant,cycle)
    for metric in ['cpu_seconds','wall_seconds','elapsed']:
        def total(version,scan=None,order=None):
            q=[r for i,r in enumerate(data['rows']) if r['version']==version and r['cycle']>=0 and
                (scan is None or cases[r['site']][0]==scan) and (order is None or (r['cycle']+i//6)%2==order)]
            assert len(q)==(12 if scan is None else 2)*(2 if order is None else 1)
            return sum((r if metric=='elapsed' else r['summary'])[metric] for r in q)/(2 if order is None else 1)
        def score(scan=None,order=None):
            a=total('limited',scan,order)
            b=total('extended',scan,order)
            return dict(limited=a,extended=b,ratio=a/b,saved=1-b/a)
        result[metric]=dict(overall=score(),by_scan={k:score(k) for k in sorted(fields['scrolls'])},orders=[score(order=i) for i in range(2)])
    v=result['cpu_seconds']
    success=(v['overall']['saved']>=.15 and min(t['saved'] for t in v['orders'])>0 and
             sum(t['saved']>0 for t in v['by_scan'].values())>=5)
    return dict(gate=success,matched=96,matched_default=ident,times=result)
def experiment(path,check):
    src=tr.D/'inputs-scan1.json'
    assert sha(path)==REPORT and sha(D/'with-tests.patch')==PATCH
    old=read(path)
    fields,cases=tr.edition(src) if check else tr.inputs(src)
    assert old['pins']==tr.identity(src) and old['complete'] and old['code']==tr.integrity()
    final=D/'results.json'
    if not check:
        folder=D/('run-'+str(time.time_ns()))
        folder.mkdir()
        b=read(D/'build/build.json')
        assert b['driver']==sha(P(__file__)) and b['patch']==PATCH
        rec=dict(complete=False,previous=sha(path),inputs=sha(src),build=b,code=tr.integrity(),rows=[])
        for j,(site,(scan,zone,c)) in enumerate(sorted(cases.items())):
            anchor=next(r for r in old['rows'] if r['method']=='limited' and r['site']==site)
            for key,cycle in schedule(j):
                a=launch(folder,len(rec['rows']),site,scan,zone,c,fields,key,cycle,b['binaries'])
                rec['rows'].append(a)
                tr.rp.write(folder/'partial.json',rec)
                assert tr.sig(a)==tr.sig(anchor),(site,key,cycle)
            print(site,[round(r['summary']['cpu_seconds'],3) for r in rec['rows'][-4:]],flush=True)
        rec['stats']=analyze(rec,src,fields,cases,old)
        rec['complete']=True
        tr.rp.write(final,rec)
    rec=read(final)
    s=analyze(rec,src,fields,cases,old)
    assert rec['complete'] and rec['stats']==s
    print('identical',s['matched'],'agrees with exhaustive',s['matched_default'],'gate',s['gate'])
    for k,v in s['times'].items():print(k,v['overall'])
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('step',choices=['build','run','check'])
    ap.add_argument('folder',type=P)
    ap.add_argument('source',type=P,help='villa root at build time, original six-scan observations otherwise')
    args=ap.parse_args()
    transfer(args.folder.resolve())
    if args.step=='build':build(args.source.resolve())
    else:experiment(args.source.resolve(),args.step=='check')
if __name__=='__main__':
    assert __debug__
    main()
