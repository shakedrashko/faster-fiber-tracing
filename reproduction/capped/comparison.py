"""Draw the actual long-run pages alongside the two same-setting comparisons."""
from pathlib import Path as P
import argparse,os,hashlib,json,math,statistics
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from numcodecs import Zstd
try:import msgpack
except ImportError:from pip._vendor import msgpack
HERE=P(__file__).resolve().parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pages(rows,src):
    output=[]
    for i,r in enumerate(rows):
        [(name,h)]=r['pages'].items()
        f=src/('job-%02d'%i)/'out/tiles'/name
        assert name=='41_32_39.msgpack.zst' and sha(f)==h
        doc=msgpack.unpackb(Zstd().decode(f.read_bytes()),raw=False)
        assert doc['coordinate_units']=='base_voxels' and doc['version']==2
        lines=[np.array(x['points_base'],dtype='d') for x in doc['pieces']]
        assert len(lines)==r['summary']['pieces']==111 and sum(map(len,lines))==r['points']==19436
        length=sum(np.linalg.norm(np.diff(x,axis=0),axis=1).sum() for x in lines)
        assert math.isclose(length,r['summary']['kept_base'],rel_tol=1.e-6)
        output.append(lines)
    assert all(a['pages']==rows[0]['pages'] for a in rows)
    return output
@lru_cache(None)
def font(size,bold):
    fn=('segoeuib.ttf','DejaVuSans-Bold.ttf','Arial Bold.ttf') if bold else ('segoeui.ttf','DejaVuSans.ttf','Arial.ttf')
    for p in [P(os.environ.get('WINDIR','C:/Windows'))/'Fonts',P('/usr/share/fonts/truetype/dejavu'),P('/System/Library/Fonts/Supplemental')]:
        for name in fn:
            if (p/name).is_file():return ImageFont.truetype(str(p/name),size)
    raise RuntimeError('Install DejaVu Sans')
def chart(track,six,src,target):
    inputs=read(track);trials=inputs['rows']
    assert inputs['complete'] and len(trials)==4
    assert [r['version'] for r in trials]==['reference','candidate','candidate','reference']
    assert all(q['effective']==trials[0]['effective'] for q in trials)
    c=trials[0]['effective']
    assert c['trace']['sampling_window_voxels']==24 and c['trace']['lazy_lookahead'] and c['trace']['lookahead_parent_cap']==32
    assert c['stream']['workers']==1
    lines=pages(trials,src)
    box=np.array(c['stream']['box_base_xyz'])
    x,y,z=box[0];sx,sy,sz=box[1]-box[0]
    assert sx==sy==2560 and sz==2000
    cmd=inputs['result']['times']['command']
    assert all(math.isclose(cmd[method],statistics.fmean(trials[i]['elapsed'] for i in ids))
               for method,ids in [('reference',[0,3]),('extended',[1,2])])
    grid=read(six)
    assert grid['complete'] and grid['stats']['matched']==96
    runs=grid['stats']['times']['wall_seconds']
    for k in ('limited','extended'):
        assert math.isclose(sum(v[k] for v in runs['by_scan'].values()),runs['overall'][k])
    W,H,M=1680,1080,2
    img=Image.new('RGB',(W*M,H*M),'#F5F7F7')
    g=ImageDraw.Draw(img)
    black='#142C40';muted='#455E6D';teal='#006758';slate='#4F718B'
    def label(xx,yy,t,pt=20,b=False,ink=black,right=1648):
        f=font(pt*M,b)
        assert xx+g.textlength(t,font=f)/M<=right,(xx,t,right)
        g.text((xx*M,yy*M),t,font=f,fill=ink)
    def rect(xx,yy,ww,hh,color):
        g.rectangle((xx*M,yy*M,(xx+ww)*M-1,(yy+hh)*M-1),fill=color)
    label(46,29,'PHercParis4    /    Same fiber paths with the 32-parent search',39,True)
    label(46,95,'One tracing worker, lazy lookahead and a 24-voxel sampling window. Each image below is decoded from its own measured output.',21,False,muted)
    tones=np.array([[67,109,158],[68,190,205],[255,226,148]])
    def color(depth):
        a=max(0.,min(1.,(depth-z)/sz))
        i=int(a>=.5);v=2*a-i
        return tuple(map(int,np.rint((1-v)*tones[i]+v*tones[i+1])))
    for j,(title,metric) in enumerate([('Upstream','reference'),('Extended bound','extended')]):
        X,Y,size=46+533*j,202,512
        label(X,151,title,25,True,black if not j else teal,X+size)
        label(X+396,150,'%.1f s'%cmd[metric],25,True,black if not j else teal,X+size)
        rect(X,Y,size,size,'#0E2032')
        q=np.concatenate([np.stack([p[:-1],p[1:]],axis=1) for p in lines[j]])
        q=q[np.argsort(q[:,:,2].mean(axis=1),kind='stable')]
        p=np.rint(((q[:,:,:2]-[x,y])/sx*(size-6)+[X+3,Y+3])*M).astype(int)
        assert np.all(p>=[X*M,Y*M]) and np.all(p<=[(X+size)*M,(Y+size)*M])
        for a,b in zip(p,q):g.line([tuple(t) for t in a],fill=color(b[:,2].mean()),width=3)
        label(X+size-97,Y+17,'1 mm',17,True,'white')
        rect(X+size-105,Y+50,round((size-6)*1000/2.4/sx),4,'white')
    label(46,734,'Full XY projection. Color shows depth along Z.',20,False,muted)
    label(723,737,'Low',16,False,muted)
    for j in range(215):rect(771+j,745,1,10,color(z+j/214*sz))
    label(1000,737,'High',16,False,muted)
    rect(1130,146,502,621,'#FFFFFF')
    label(1158,168,'Time saved per command',23,True,black)
    label(1153,208,'%.1f%%'%(cmd['saved']*100),68,True,teal)
    label(1158,322,'Two runs per version',20,True)
    for i,(tag,n) in enumerate([('Upstream','reference'),('Extended','extended')]):
        Y=370+i*75
        label(1158,Y,tag,19)
        pair=[0,3] if i==0 else [1,2]
        label(1392,Y,'%.2f s   /   %.2f s'%tuple(trials[k]['elapsed'] for k in pair),18,True)
        rect(1158,Y+35,round(431*cmd[n]/cmd['reference']),15,slate if not i else teal)
    rect(1158,525,438,2,'#D6E3E7')
    label(1158,550,'One identical output in all four runs',20,True)
    label(1158,598,'111 pieces    /    19,436 vertices',20)
    label(1158,638,'474 completed pairs per command',19)
    label(1158,679,'%.2f seconds saved on average'%(cmd['reference']-cmd['extended']),19)
    label(1158,718,'Local inputs and read logging included',18,False,muted)
    rect(46,800,1586,2,'#CBD9DE')
    label(46,823,'Same cap on six additional scrolls',25,True)
    label(46,866,'All 96 paired pages reproduced.',20)
    label(46,905,'%.1f%% less native tracing time overall.'%(100*runs['overall']['saved']),20,True,teal,515)
    label(46,944,'12 small regions, two timed runs each.',18,False,muted,515)
    for j,(name,v) in enumerate(sorted(runs['by_scan'].items())):
        X=530+184*j
        label(X,828,name,18,True)
        for i,(key,col) in enumerate([('limited',slate),('extended',teal)]):
            rect(X,881+i*23,round(145*v[key]/v['limited']),13,col)
        label(X,939,'%.1f%% saved'%(100*v['saved']),18,True,teal)
    label(46,1005,'Paris 4 times include the Python command. Six-scroll bars show native time relative to each upstream mean. Blue is upstream and green is extended.',18,False,muted)
    label(46,1039,'Timing covers the tracing stage with precomputed inputs on a shared CPU workstation. The results do not estimate whole-scroll runtime.',18,False,muted)
    img.resize((W,H),Image.Resampling.LANCZOS).save(target)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pages',type=P,default=HERE/'pages')
    p.add_argument('--output',type=P,default=HERE/'comparison.png')
    a=p.parse_args()
    chart(HERE/'long-time.json',HERE/'results.json',a.pages,a.output)
