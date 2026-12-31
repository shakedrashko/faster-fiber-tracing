"""Stage an isolated, bounded reproduction of the saved six-scan comparison."""
import argparse,concurrent.futures,hashlib,re,shutil,subprocess,sys,time,urllib.request
from pathlib import Path as P
from transfer import D,BASE,inputs,edition,read,require,sha,rp,integrity
CONE=D.parent/'cone'
MANIFEST='inputs-scan1.json'
PIN='6bee5412c136'
S3='https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/'
def files():
    p=D/MANIFEST
    require(sha(p).startswith(PIN),'manifest')
    pack,cases=edition(p)
    require(len(cases)==12 and read(D/'published.json')['base']==S3,'host or population')
    for s,scan in sorted(pack['scrolls'].items()):
        require(re.fullmatch(r'PHerc[0-9A-Z]+',s),'scan id')
        for k,row in scan['files'].items():
            prefix,key=k.split('/',1)
            src=scan['sources'][prefix]
            require(prefix in ('original','ct.zarr') and src.startswith(s+'/') and src.endswith('.zarr/'),'type')
            require(re.fullmatch(r'[A-Za-z0-9_./-]+',src+key) and '//' not in src+key and '..' not in src+key,'path')
            require(row['status']==200 and 0<row['bytes']<=2097152 and re.fullmatch('[a-f0-9]{64}',row['sha256']),'size or status')
            yield s+'/'+k,S3+src+key,row
def pin():
    p=D/MANIFEST
    fields=read(p)
    hashes=integrity()
    require(sha(BASE/'code/checks.json')=='8ec85fbb415d82602c813ef52fe512ca556fa90dcc4a1104a7b8b3ea1bb6f5f1','code')
    cone=read(D/'cone-build.json')
    if (CONE/'build.json').is_file():require(cone==read(CONE/'build.json'),'build metadata')
    for name,digest in cone['source'].items():
        if not name.endswith('.cpp'):require(sha(CONE/name)==digest,name)
    ask=[(BASE/'verify.py','sheetnormal/verify.py')]
    for k in [*hashes,'checks.json']:
        ask.append((BASE/'code'/k,'sheetnormal/code/'+k))
    for k in ['portable.py',*[x for x in cone['source'] if not x.endswith('.cpp')]]:
        ask.append((CONE/k,'cone/'+k))
    src={MANIFEST,'repeat.py','transfer.py','cone-build.json','TRANSFER.md','catalogue.py','edges.py',
         *fields['stamp'],*read(D/'selection.json')['pins']}
    for k in sorted(src):
        require(re.fullmatch('[A-Za-z0-9_.-]+',k) and '..' not in k,'source path')
        ask.append((D/k,'sources/'+k))
    return ask
def copy(src,dst,digest):
    require(src.is_file() and sha(src)==digest,'source '+str(src))
    require(dst.resolve()==dst,'alias')
    dst.parent.mkdir(parents=True,exist_ok=True)
    if not dst.exists():
        tmp=dst.with_name(dst.name+'.part')
        with tmp.open('xb') as out,src.open('rb') as stream:shutil.copyfileobj(stream,out)
        require(sha(tmp)==digest,'copy')
        tmp.rename(dst)
    require(sha(dst)==digest,'target '+str(dst))
def stage(root):
    require(not root.is_relative_to(D.parent) and not D.parent.is_relative_to(root),'use a fresh directory outside the package')
    require(not (root/'sheet-normal').exists(),'use sheetnormal within the lab')
    for src,rel in pin():copy(src,root/rel,sha(src))
    print('Staged reproduction code in',root,flush=True)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a):return None
def get(item,folder,cache):
    path,url,r=item
    f=folder/path
    require(f.resolve()==f,'destination')
    f.parent.mkdir(parents=True,exist_ok=True)
    if cache:copy(cache/path,f,r['sha256'])
    elif not f.exists():
        for attempt in range(4):
            try:
                with urllib.request.build_opener(NoRedirect()).open(url,timeout=60) as x:
                    require(x.status==200 and x.geturl()==url,'remote')
                    data=x.read(r['bytes']+1)
                break
            except OSError:
                if attempt==3:raise
                time.sleep(2**attempt)
        require(len(data)==r['bytes'] and hashlib.sha256(data).hexdigest()==r['sha256'],'download '+path)
        tmp=f.with_name(f.name+'.part')
        with tmp.open('xb') as stream:stream.write(data)
        tmp.rename(f)
    require(f.stat().st_size==r['bytes'] and sha(f)==r['sha256'],'file '+path)
def data(cache):
    require(BASE.name=='sheetnormal','run this command in the staged lab')
    folder=D/'scratch'
    pack,cases=edition(D/MANIFEST)
    for s,r in pack['scrolls'].items():
        (folder/s).mkdir(parents=True,exist_ok=True)
        for name in ['ct-files.json','cases.json']:
            f=folder/s/name
            if not f.exists():rp.write(f,dict(sites=r['sites']))
    # Materialize shared directories before parallel resolve() calls. On Windows
    # a concurrent mkdir can leave the extended-length prefix on a partial path.
    todo=list(files())
    for parent in sorted({(folder/path).parent for path,_,_ in todo}):
        require(parent.resolve()==parent,'directory alias')
        parent.mkdir(parents=True,exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda item:get(item,folder,cache),todo))
    inputs(D/MANIFEST)
    print('All inputs verified.')
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step',choices=['check','local','stage','data','run'])
    parser.add_argument('--lab',type=P)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--fetch',action='store_true')
    group.add_argument('--cache',type=P)
    a=parser.parse_args()
    assets=list(files())
    require(len(assets)==len({p for p,_,_ in assets})==937,'files')
    require(sum(r['bytes'] for _,_,r in assets)==662169985,'bytes')
    code=pin()
    print('Pinned',len(code),'source files and',len(assets),'public data files.')
    if a.step=='stage':
        require(a.lab is not None,'--lab')
        stage(a.lab.resolve())
    elif a.step=='data':
        require(a.fetch or a.cache,'--cache or --fetch required')
        data(a.cache.resolve() if a.cache else None)
    elif a.step=='local':inputs(D/MANIFEST)
    elif a.step=='run':
        require(BASE.name=='sheetnormal','run from the staged lab')
        inputs(D/MANIFEST)
        subprocess.run([sys.executable,'-B','-u',D/'transfer.py','transfer',MANIFEST],check=True)
if __name__=='__main__':
    require(__debug__,'assertions')
    main()
