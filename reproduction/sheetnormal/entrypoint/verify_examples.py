"""Apply a two-line example-only fix to temporary copies of pinned trace configs."""
from pathlib import Path as P
import hashlib,json,sys,tempfile,subprocess
D=P(__file__).resolve().parent
ROOT=P('vesuvius/docs/examples/wgraph_unwrap_pipeline')
PIN={'trace.json':'c809119759e49e0da111e581fb29a531cd3ab1eb','slab/trace.json':'34f5d02622a1b0ddf4f51aae0d9435e42fc0e7d4'}
def check(cond):
    if not cond:raise ValueError("incorrect source, change or configuration")
def parse(body):
    return json.loads(body.replace(b'$'+b'{TRACE_WORKERS}',b'1').replace(b'$'+b'{TRACE_ACTIVE_FIBERS}',b'8'))
def run(source):
    with tempfile.TemporaryDirectory() as f:
        temp=P(f)
        old={}
        for k,h in PIN.items():
            b=(source/ROOT/k).read_bytes()
            check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==h)
            tmp=temp/ROOT/k
            tmp.parent.mkdir(exist_ok=True,parents=True)
            tmp.write_bytes(b)
            x=parse(b)
            check(x.pop('cache_bytes')=='auto' and len(x['trace'])==41)
            old[k]=x
        patch=D/'examples.patch'
        subprocess.run(['git','apply','--check',str(patch)],cwd=temp,check=True)
        subprocess.run(['git','apply',str(patch)],cwd=temp,check=True)
        for k in PIN:
            x=parse((temp/ROOT/k).read_bytes())
            check(x==old[k] and x.get('cache_bytes') is None)
            print(k,'exact change, 41 settings retained')
if __name__=='__main__':run(P(sys.argv[1]).resolve())
