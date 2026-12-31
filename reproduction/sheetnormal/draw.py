"""Compare recorded Paris 4 page geometry and measured native stream runtimes.
Chart coordinates come only from the two compressed outputs, checked separately.
Run with Python, NumPy, Pillow, numcodecs (Zstd) and msgpack."""
from pathlib import Path as P
import argparse,json,hashlib,os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from numcodecs import Zstd
try:import msgpack
except ImportError:from pip._vendor import msgpack
HERE=P(__file__).resolve().parent
from verify import experiment,PROFILE
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read_page(file,r):
    [(key,h)]=r['pages'].items()
    assert sha(file)==h
    raw=Zstd().decode(file.read_bytes())
    b=msgpack.unpackb(raw,raw=False)
    assert b['version']==2 and b['attribute_schema_version']==1 and b['coordinate_units']=='base_voxels'
    pts=[np.array(x['points_base'],dtype='d') for x in b['pieces']]
    assert all(p.ndim==2 and p.shape[1]==3 and len(p)>=48 and np.isfinite(p).all() for p in pts)
    assert sum(map(len,pts))==r['read']['vertices'] and len(pts)==r['read']['records']
    return pts,h,b
def stats(pts):
    lengths=np.array([np.linalg.norm(np.diff(p,axis=0),axis=1).sum() for p in pts])
    return dict(count=len(pts),vertices=sum(map(len,pts)),length=float(lengths.sum()),longest=float(lengths.max()))
def case(batch,folder,native):
    timings={}
    rows={}
    for k in ('reference','candidate'):
        runs=[r for r in batch if r['version']==k and r['workers']==1 and not r['probe'] and r['mode']=='main']
        rows[k]=runs[0]
        timings[k]=sum(t['summary']['wall_seconds'] for t in runs)/len(runs)
    def source(k):
        row=rows[k]
        base=folder/row['part']
        if native:base=base/'tiles'
        return base/next(iter(row['pages']))
    assert rows['reference']['read']==rows['candidate']['read']
    runs={}
    paths={}
    for k in ('reference','candidate'):
        record=rows[k]
        file=source(k)
        p,h,blob=read_page(file,record)
        paths[k]=p
        runs[k]=dict(**stats(p),wall=timings[k],sha256=h,bytes=file.stat().st_size)
    assert runs['candidate']['sha256']==runs['reference']['sha256']
    assert len(paths['candidate'])==len(paths['reference'])
    assert all(np.array_equal(x,y) for x,y in zip(paths['reference'],paths['candidate']))
    return paths,dict(tile=rows['reference']['read']['tiles'][0],runs=runs)
def font(sz,bold=False):
    roots=(P(os.environ.get('WINDIR',''))/'Fonts',P('/usr/share/fonts/truetype/dejavu'),P('/System/Library/Fonts/Supplemental'))
    for name in (('segoeuib.ttf','DejaVuSans-Bold.ttf','Arial Bold.ttf') if bold else ('segoeui.ttf','DejaVuSans.ttf','Arial.ttf')):
        for r in roots:
            if (r/name).is_file():return ImageFont.truetype(str(r/name),sz)
    raise FileNotFoundError('Use a local font, e.g. DejaVu Sans')
def plot(rows,dest,meta):
    core,limit,_,_=PROFILE[meta['profile']]
    height=291+402*len(rows)
    footer=height-105
    S=2
    im=Image.new('RGB',(1520*S,height*S),'#f8fafc')
    d=ImageDraw.Draw(im)
    dark='#10233b';dim='#405775';teal='#087766'
    def line(a,b,color,width=1):d.line(tuple(int(s*S) for s in a+b),color,width*S)
    def txt(x,y,z,size=20,color=dark,b=False):d.text((x*S,y*S),z,font=font(size*S,b),fill=color)
    def box(x,y,w,h,c):d.rectangle((x*S,y*S,(x+w)*S,(y+h)*S),fill=c)
    txt(41,20,'Paris 4   /   Native fiber tracing',33,dark,True)
    txt(41,74,f"{core}-voxel seed tiles, one tracking worker, same predictions. Travel limit of {limit:,} base voxels in each direction. Local boxes.",21,dim)
    txt(41,130,'Upstream',23,dark,True)
    txt(533,130,'Bounded search',23,dark,True)
    txt(1044,130,'Mean wall time per tile',23,dark,True)
    for j,(site,(paths,r)) in enumerate(rows.items()):
        top=177+j*402
        center=np.array(r['tile'])*core+core/2
        def project(v):
            u=v-center
            # Tangential coordinate horizontally, native z down. Same small oblique view for both panels.
            a,b=(1,0) if site in ('east','west') else (0,1)
            return np.column_stack([u[:,a]+u[:,b]*.28,u[:,2]-.13*u[:,b],u[:,b]])
        p=np.vstack([project(v) for v in paths['reference']])
        scale=min(430/max(1,np.ptp(p[:,0])),274/max(1,np.ptp(p[:,1])))
        middle=(p.max(axis=0)+p.min(axis=0))[:2]/2
        for idx,key in enumerate(('reference','candidate')):
            left=41+idx*492
            box(left,top,466,333,'#101e30')
            for v in sorted((project(v) for v in paths[key]),key=lambda z:z[:,2].mean()):
                y=(v[:,:2]-middle)*scale+[left+233,top+151]
                shade=np.clip((v[:,2].mean()+350)/700,0,1)
                ink=tuple(int(z) for z in ((1-shade)*np.array([69,145,208])+shade*np.array([168,246,211])))
                d.line([(round(x*S),round(y*S)) for x,y in y],fill=ink,width=3,joint='curve')
            bar=next(x for x in (200,100,50,25,10,5,2,1) if x*scale<=137)
            line((left+15,top+313),(left+15+round(bar*scale),top+313),'white',2)
            txt(left+21+round(bar*scale),top+300,str(bar)+' base voxels in projection',14,'white')
            txt(left,top+336,'SHA-256  '+r['runs'][key]['sha256'][:24],16,dim)
        left=1044
        a,b=[r['runs'][t] for t in ('reference','candidate')]
        txt(left,top+3,site.title()+'   '+str(tuple(r['tile'])),22,dark,True)
        for z,(t,k,c) in enumerate(((a,'Upstream','#51677d'),(b,'Bounded search',teal))):
            y=top+56+z*69
            txt(left,y,k,18,dim)
            txt(left+269,y,f"{t['wall']:,.2f} s",18,dark,True)
            box(left,y+34,397,14,'#e3e9ed')
            box(left,y+34,397*t['wall']/max(a['wall'],b['wall']),14,c)
        txt(left,top+203,f"{a['wall']/b['wall']:.2f}x",36,teal,True)
        txt(left,top+267,f"{a['count']} pieces, {a['vertices']:,} vertices",20,dark)
        txt(left,top+303,f"{a['bytes']:,} bytes identical",20,teal,True)
    line((41,footer),(1477,footer),'#d9e1e5',2)
    timing='One timed run' if meta['repeats']==1 else f"Mean of {meta['repeats']} timed runs"
    txt(41,footer+12,f"Native trace at villa 521da2e0. {timing} per build and site. Audit runs excluded. Local timings.",18,dim)
    txt(41,footer+47,'Each panel uses its own recorded output. Color shows depth. Timings cover the tracing stage. Hashes are abbreviated.',18,dim)
    im.resize((1520,height),Image.Resampling.LANCZOS).save(dest)

def draw(report,dest,cache=None):
    r=load(report)
    native=report.name=='observations.json'
    if cache is None and not native:raise ValueError('native observations.json or a matching local page cache required')
    folder=report.parent if native else cache/report.stem
    groups=experiment(r,folder,flat=not native)
    rows={site:case(batch,folder,native) for site,batch in groups.items()}
    plot(rows,dest,r)
    print([(s,a['runs']['candidate']['vertices']) for s,(_,a) in rows.items()])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without -O')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=P)
    p.add_argument('--cache',type=P,help='optional private cache of original page files')
    p.add_argument('--out',required=True,type=P)
    args=p.parse_args()
    if args.out.exists() or args.out.suffix.lower()!='.png':p.error('Choose a new PNG path')
    draw(args.report,args.out,args.cache)
