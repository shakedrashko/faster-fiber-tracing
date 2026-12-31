"""Use the existing six-scroll binary pair to compare full search with and without the integrated patch."""
import sys, os, time, subprocess, math
from pathlib import Path as P
import pair
from pair import D, sha, read, run
OUTPUT=D/'full.json'

def pins():
    return {f.name:sha(f) for f in (P(__file__),D/'FULL.md',D/'pair.py',D/'results.json',D/'with-tests.patch')}

def schedule(site):
    for v,cycle in pair.schedule(site):
        yield ('upstream' if v=='limited' else 'patched'),cycle

def binary(v,cycle):
    return ('small_reference' if v=='upstream' else 'extended')+('_probe' if cycle<0 else '_plain')

def launch(root,site,scan,zone,n,v,cycle,build):
    folder=pair.tr.D/'scratch'/scan
    audit=cycle<0
    exe=pair.tr.executable('base',audit) if v=='upstream' else D/'build'/binary(v,cycle)
    assert exe.name==binary(v,cycle) and sha(exe)==build['binaries'][exe.name]
    part='case-%03d'%n
    out=root/part
    assert not out.exists()
    command=[exe,'volume',zone,128,240,8,out,'main',8,1,1,0,1]
    env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',GLIBC_TUNABLES='glibc.malloc.tcache_count=65535')
    start=time.monotonic()
    run(folder,*command,env=env,stdout=subprocess.DEVNULL)
    duration=time.monotonic()-start
    row=dict(site=site,method='base',version=v,part=part,cycle=cycle,elapsed=duration,
             summary=read(out/'summary.json'),read=read(out/'checked.json'),binary=sha(exe),
             pages={f.name:sha(f) for f in (out/'tiles').glob('*.msgpack.zst')})
    assert P(row['read']['config'].pop('ct_locator'))==folder/'ct.zarr'
    if audit:
        row['opened']=sorted([[k,int(s)] for k,s in (line.split('\t') for line in (out/'input-keys.tsv').read_text().splitlines())])
    return row

def compare(record,old,capped,src,fields,sites):
    assert record['pins']==pins() and record['complete']
    assert record['build']==capped['build']
    assert capped['stats']==pair.analyze(capped,src,fields,sites,old)
    assert record['inputs']==capped['inputs'] and record['code']==capped['code']
    assert record['previous']==pair.REPORT==capped['previous']
    assert len(record['rows'])==72
    matched=switched=pieces=vertices=0
    for j,(site,(scan,zone,c)) in enumerate(sorted(sites.items())):
        base=[r for r in old['rows'] if r['site']==site and r['method']=='base']
        assert len(base)==3 and all(pair.tr.sig(r)==pair.tr.sig(base[0]) for r in base)
        ref=base[0]
        test=record['rows'][6*j]
        cap=capped['rows'][6*j]
        assert cap['site']==site
        for k,(v,cycle) in enumerate(schedule(j)):
            n=6*j+k
            r=record['rows'][n]
            assert (r['site'],r['method'],r['version'],r['cycle'],r['part'])==(site,'base',v,cycle,'case-%03d'%n)
            assert r['binary']==record['build']['binaries'][binary(v,cycle)]
            assert not pair.tr.validate(r,fields['scrolls'][scan],c)
            assert pair.tr.sig(r)==pair.tr.sig(ref)
            if v=='upstream':assert r['binary']==next(t['binary'] for t in base if t['cycle']==cycle)
        matched+=sum(h==ref['pages'][k] for k,h in test['pages'].items())
        switched+=sum(h!=cap['pages'][k] for k,h in test['pages'].items())
        pieces+=ref['summary']['pieces']
        vertices+=ref['read']['vertices']
    assert matched==96 and switched==96-capped['stats']['matched_default']
    def measure(key,scan=None,order=None):
        subset=[r for n,r in enumerate(record['rows']) if r['cycle']>=0 and
                (scan is None or sites[r['site']][0]==scan) and (order is None or (n//6+r['cycle'])%2==order)]
        def total(v):
            a=[(r if key=='elapsed' else r['summary'])[key] for r in subset if r['version']==v]
            assert len(a)==(12 if scan is None else 2)*(2 if order is None else 1)
            return sum(a)/(2 if order is None else 1)
        a,b=total('upstream'),total('patched')
        return dict(original=a,extended=b,ratio=a/b,saved=1-b/a)
    times={key:dict(overall=measure(key),orders=[measure(key,order=i) for i in (0,1)],
                    by_scan={scan:measure(key,scan=scan) for scan in sorted(fields['scrolls'])})
           for key in ('wall_seconds','cpu_seconds','elapsed')}
    return dict(matched=matched,different_after_switch=switched,pieces=pieces,vertices=vertices,times=times)

def main(action,src,old_file):
    pair.transfer(src)
    tr=pair.tr
    assert sha(old_file)==pair.REPORT
    old=read(old_file)
    capped=read(D/'results.json')
    src=src/'inputs-scan1.json'
    assert sha(D/'with-tests.patch')==pair.PATCH and old['complete'] and old['code']==tr.integrity()
    assert old['pins']==tr.identity(src) and capped['complete']
    fields,sites=tr.inputs(src) if action=='run' else tr.edition(src)
    if action=='run':
        assert not OUTPUT.exists()
        root=D/('full-'+str(time.time_ns()))
        root.mkdir()
        build=read(D/'build/build.json')
        assert build==capped['build']
        record=dict(build=build,pins=pins(),previous=sha(old_file),code=tr.integrity(),inputs=sha(src),rows=[],complete=False)
        for j,(name,(scan,zone,c)) in enumerate(sorted(sites.items())):
            anchor=next(t for t in old['rows'] if t['site']==name and t['method']=='base')
            for v,cycle in schedule(j):
                row=launch(root,name,scan,zone,len(record['rows']),v,cycle,build)
                record['rows'].append(row)
                tr.rp.write(root/'partial.json',record)
                assert not tr.validate(row,fields['scrolls'][scan],c)
                assert tr.sig(row)==tr.sig(anchor),(name,v,cycle)
            print(name,[round(r['summary']['wall_seconds'],3) for r in record['rows'][-4:]],flush=True)
        record['complete']=True
        record['result']=compare(record,old,capped,src,fields,sites)
        tr.rp.write(OUTPUT,record)
    record=read(OUTPUT)
    result=compare(record,old,capped,src,fields,sites)
    assert result==record['result']
    print('Matched',result['matched'],'changed after switching',result['different_after_switch'])
    for k,t in result['times'].items():print(k,t['overall'])

if __name__=='__main__':
    assert __debug__ and sys.argv[1] in ('run','check') and len(sys.argv)==4
    main(sys.argv[1],P(sys.argv[2]).resolve(),P(sys.argv[3]).resolve())
