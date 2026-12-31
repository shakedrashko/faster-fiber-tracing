"""Stage optional Paris 4 replay programs next to the portable six-scroll experiment."""
import argparse,sys,shutil,subprocess
from pathlib import Path as P
ROOT=P(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'sources'))
import repeat as rep
from repeat import require,sha
def stage(lab):
    rep.stage(lab)
    for path in ('live-decisions/PLAN.md','live-decisions/compile.py','live-decisions/validate.inc',
                 'live-decisions/run.py','long-controls/PROTOCOL.md','long-controls/long_modes.py','long-controls/extra-1.json'):
        p=ROOT/path
        rep.copy(p,lab/path,sha(p))
    print('Ready to build the six-volume or Paris 4 replay from the lab directory.')
def halo(lab,fetch,cache):
    home=lab/'long-controls'
    sys.path.insert(0,str(home))
    import long_modes as lm
    require(lm.D==home and lm.BASE==lab/'sheetnormal','not the staged lab')
    extr='extra-1.json'
    root=lab/'sheetnormal/work'/('long-'+sha(home/extr)[:14])
    rows=list(lm.extra(extr))
    require(len(rows)==1,'supplemental key count')
    for path,url,m in rows:
        require(url.startswith('https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHercParis4/'),'input host')
        if not (fetch or cache):require((root/path).is_file(),'--fetch or --cache required')
        rep.get((path.as_posix(),url,m),root,cache)
        print('Long control verified',path,m['bytes'])
def readback(observation):
    from shape import read,collect,tests,assess
    import audit,json
    d=read(observation)
    report=audit.summarize(d)
    tests()
    cases=collect(d,observation.parent,True)
    require(len(cases)==12,'sites')
    for t in (1.,.5):
        x=assess(cases,t)
        print(t,json.dumps(x['totals'],sort_keys=True,allow_nan=False))
    print('Input and page identities rechecked in',observation.parent)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('op',choices=['stage','halo','geometry'])
    ap.add_argument('path',type=P)
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--cache',type=P)
    group.add_argument('--fetch',action='store_true')
    a=ap.parse_args()
    f=a.path.resolve()
    if a.op=='geometry':return readback(f)
    require(not f.is_relative_to(ROOT) and not ROOT.is_relative_to(f),'separate lab')
    if a.op=='stage':return stage(f)
    return halo(f,a.fetch,a.cache.resolve() if a.cache else None)
if __name__=='__main__':
    require(__debug__,'assertions')
    main()
