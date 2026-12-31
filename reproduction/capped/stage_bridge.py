"""Copy the reference records into a fresh paired lab and prepare a separate extended fixture."""
from pathlib import Path as P
import hashlib,json,os,sys
ROOT=P(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'sources'))
import repeat
from repeat import sha,require,copy
def take(key,lab):
    f=ROOT/key
    copy(f,lab/key,sha(f))
def stage(lab,inputs):
    require(lab.is_dir() and (lab/'sheetnormal').is_dir(),'stage the paired lab first')
    require(not lab.is_relative_to(ROOT) and not ROOT.is_relative_to(lab),'separate directories')
    for key in ['capped/BRIDGE.md','capped/bridge.py','capped/pair.py','capped/with-tests.patch',
                'capped/PLAN.md','long-controls/extra-1.json','sheetnormal/reports/run-small-1798629054697440837.json',
                'sheetnormal/reports/run-long-1798632912996960530.json','long-controls/reports/long-controls-1798638446030390541.json']:
        take(key,lab)
    if inputs:
        work=lab/'sheetnormal/work'
        extra=lab/'long-controls/extra-1.json'
        dst=work/('long-'+sha(extra)[:14])
        previous=json.loads(extra.read_bytes())
        for k,v in previous.items():
            require((dst/k).is_file() and sha(dst/k)==v['sha256'],'stage the additional object with more.py halo')
        rp=repeat.rp
        for profile in ('small','long'):
            src=work/('inputs-'+profile)
            for p,_,m in rp.declare(profile):
                old=src/p
                require(old.resolve()==old and old.is_file() and sha(old)==m['sha256'],'prepare '+profile)
                if profile!='long':continue
                new=dst/p
                require(new.resolve()==new and new.is_relative_to(dst),'alias')
                new.parent.mkdir(parents=True,exist_ok=True)
                if not new.exists():os.link(old,new)
                require(sha(new)==m['sha256'],'link')
        print('Both profiles staged. Existing fixture files are shared read-only by convention.')
if __name__=='__main__':
    require(__debug__ and len(sys.argv) in (2,3),'stage_bridge.py LAB [--inputs]')
    stage(P(sys.argv[1]).resolve(),sys.argv[2:]==['--inputs'])
