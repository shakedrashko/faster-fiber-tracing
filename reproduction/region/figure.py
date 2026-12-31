"""Render actual paths clipped to a fixed central slab, with timings over the entire box."""
from run_region import *
from PIL import Image,ImageDraw
import numpy as np
from plot import face,band,parts
import report
def minutes(t):
    m,s=divmod(round(t),60)
    return f'{m}m {s:02d}s'
def raw_path(doc,row):
    local=D/'pages'/doc['mode']/row['part']
    if local.is_dir():return parts(row,local.parent)
    import geometry as g
    p=D/doc['group']/row['part']/'out/tiles'
    paths=g.geometry.pieces(dict(row,read=dict(records=row['pieces'],vertices=row['points'])),p)
    return g.geometry.segments(paths)
def draw(target):
    W,H=1736,1214
    scale=2
    img=Image.new('RGB',(W*scale,H*scale),'#F5F7F6')
    ink='#102F36';soft='#405C60';teal='#006C5C';ref='#486282'
    g=ImageDraw.Draw(img)
    def text(x,y,content,size=22,bold=False,color=ink,end=W-40):
        f=face(scale*size,bold)
        assert x+g.textlength(content,font=f)/scale<end,(x,end,content)
        g.text((scale*x,scale*y),content,font=f,fill=color)
    def rect(x,y,w,h,c):
        if w>0:g.rectangle((x*scale,y*scale,(x+w)*scale-1,(y+h)*scale-1),fill=c)
    text(42,21,'PHercParis4   /   Fiber tracing on 64 connected tiles',40,True)
    text(44,84,'Each pair uses the same search settings. Color shows depth in the central 0.61 mm slice of a 4.92 mm cube.',24,color=soft)
    rect(44,137,W-88,2,'#CBD8D5')
    for j,(mode,title) in enumerate([('base','Full search'),('limited','Fast search, 32 parents')]):
        doc=read(D/(mode+'.json'))
        assert doc['result']==verify(doc)
        report.OUT=D/(mode+'.json')
        report.PROOF=D/('import-'+mode+'.json')
        qual=read(D/('quality-'+mode+'.json'))
        assert qual['result']==report.summarize(doc,qual)
        times=doc['result']['paired']['command']
        x=44+846*j
        stop=x+802
        text(x,161,title,29,True,end=stop)
        text(x+460,161,'Mean time down %.1f%%'%(times['saved']*100),25,True,teal,end=stop)
        for col,(i,k,name,c) in enumerate([(1,'original','Upstream',ref),(0,'extended','Patched',teal)]):
            xx=x+410*col
            size=392
            text(xx,218,name,22,True,c,end=xx+size)
            text(xx+196,218,'Pair 1   '+minutes(doc['rows'][i]['elapsed']),21,True,c,end=xx+size)
            row=doc['rows'][i]
            a=band(raw_path(doc,row))
            assert len(a)>0
            y=264
            # Keep the same projection, orientation and depth mapping in all four panels.
            canvas=Image.new('RGB',(size*scale,size*scale),'#0C2431')
            view=ImageDraw.Draw(canvas)
            points=np.rint((a[:,:,:2]+1024.)/2048.*(size*scale-1)).astype(int)
            stops=np.array([[64,118,163],[85,209,191],[255,222,145]])
            t=np.clip((a[:,:,2].mean(axis=1)+128.)/128.,0,2)
            b=(t>=1.).astype(int)
            v=(t-b)[:,None]
            colors=np.rint((1-v)*stops[b]+v*stops[b+1]).astype(int)
            for pos,hue in zip(points,colors):
                view.line([tuple(v0) for v0 in pos],tuple(hue),width=3)
            img.paste(canvas,(xx*scale,y*scale))
            rect(xx+14,y+size-42,122,34,'#0C2431')
            rect(xx+26,y+size-24,round(500/2.4/2048*size),3,'#FAFAFA')
            text(xx+75,y+size-37,'0.5 mm',15,True,'#FAFAFA',end=xx+136)
        text(x,681,'Mean command time',22,True,end=stop)
        text(x+560,680,'%.2fx speedup'%times['ratio'],23,True,teal,end=stop)
        for i,(name,k,c) in enumerate([('Upstream','original',ref),('Patched','extended',teal)]):
            y=734+54*i
            text(x,y,name,21,True,c,end=x+130)
            rect(x+141,y+6,486,20,'#E0E8E6')
            rect(x+141,y+6,round(486*times[k]/max(times['original'],times['extended'])),20,c)
            text(x+659,y,minutes(times[k]),21,True,end=stop)
        a=qual['result']['pairs']
        text(x,858,'Path length without a match within 4 voxels',22,True,end=stop)
        for i,(k,line) in enumerate([('repeat_reference','Upstream vs its repeat'),('repeat_extended','Patched vs its repeat'),('cross','Upstream vs patched')]):
            y=902+36*i
            text(x,y,line,21,color=soft,end=x+560)
            text(x+659,y,'%.2f%%'%(100*a[k]['gaps'][1]),21,True,end=stop)
        changes=[100*(1/t-1) for t in times['orders']]
        text(x,1027,'Time change by pair',22,True,end=x+310)
        for n,delta in enumerate(changes):
            text(x+331+238*n,1027,'Pair %d   %+.1f%%'%(n+1,delta),22,True,
                 '#A64514' if delta>0 else teal,end=x+559+238*n)
    rect(44,1090,W-88,2,'#CBD8D5')
    text(44,1114,'Four tracing workers and local inputs. Two commands per build in opposite orders. Each search has its own time scale.',22,color=soft)
    text(44,1154,'Images show the first run of each build. Times and path comparisons cover the entire cube. Repeated upstream runs can also differ.',22,color=soft)
    img.resize((W,H),Image.Resampling.LANCZOS).save(target)
if __name__=='__main__':
    assert __debug__
    draw(D/'comparison.png')
