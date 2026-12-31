"""Plot the same central 256-base-voxel band of the first trial for each method.
Metrics refer to the full 1024-cubed box on both recorded passes.
"""
from geometry import *
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
import os
@lru_cache(None)
def face(size,bold=False):
    fonts=('segoeuib.ttf','DejaVuSans-Bold.ttf','Arial Bold.ttf') if bold else ('segoeui.ttf','DejaVuSans.ttf','Arial.ttf')
    for p in (P(os.environ.get('WINDIR','C:/Windows'))/'Fonts',P('/usr/share/fonts/truetype/dejavu'),P('/System/Library/Fonts/Supplemental')):
        for name in fonts:
            if (p/name).is_file():return ImageFont.truetype(str(p/name),size)
    raise FileNotFoundError('Install DejaVu Sans')
def band(t):
    a,d,L=t
    a=a-np.array(MID);b=a+d*L[:,None]
    low=np.minimum(a[:,2],b[:,2]);high=np.maximum(a[:,2],b[:,2])
    keep=(high>=-128.)&(low<128.)
    a,b=a[keep],b[keep]
    z=b[:,2]-a[:,2]
    ix=abs(z)>1e-10
    left=np.zeros_like(z);right=np.ones_like(z)
    u=(-128.-a[ix,2])/z[ix];v=(128.-a[ix,2])/z[ix]
    left[ix]=np.maximum(0.,np.minimum(u,v));right[ix]=np.minimum(1.,np.maximum(u,v))
    p=a+(b-a)*left[:,None]
    q=a+(b-a)*right[:,None]
    items=np.stack([p,q],axis=1)
    assert abs(items[:,:,2]).max()<=128.0001
    return items[np.argsort(items[:,:,2].mean(axis=1),kind='stable')]
def render(raw,calculated,folder,target):
    doc=read(raw);measures=check(raw,raw=folder)
    assert calculated['observations']==measures['observations']
    assert calculated['mean']==measures['mean'] and calculated['complete']
    scale=2
    w=1720;h=1090
    img=Image.new('RGB',(scale*w,scale*h),'#F4F6F7')
    g=ImageDraw.Draw(img)
    ink='#142A3D';secondary='#3C5667';teal='#006657'
    def label(x,y,body,size=20,bold=False,c=ink,limit=1684):
        font=face(scale*size,bold)
        assert x+g.textlength(body,font=font)/scale<limit,(body,x,limit)
        g.text((x*scale,y*scale),body,font=font,fill=c)
    def rect(x,y,a,b,fill):
        g.rectangle((x*scale,y*scale,(x+a)*scale-1,(y+b)*scale-1),fill=fill)
    label(42,22,'PHercParis4    /    Fiber tracing across eight adjacent tiles',38,True)
    label(42,84,'One 2.46 mm cube. Two tracing workers and 20 active fibers. Each panel shows the first run, clipped to the same central 0.61 mm band in Z.',20,c=secondary)
    colors=np.array([[39,83,118],[80,176,185],[255,226,151]])
    def tone(z):
        a=min(1.,max(0.,(z+128.)/256.))
        i=int(a>=.5);q=a*2-i
        return tuple(map(int,np.rint((1-q)*colors[i]+q*colors[i+1])))
    order=['base','uncapped','bounded','limited']
    titles=['Upstream default','Upstream uncapped','Bounded search','Upstream cap 32']
    for j,(m,title) in enumerate(zip(order,titles)):
        x=42+j*414;y=176;s=392
        row=next(r for r in doc['rows'] if r['method']==m and r['cycle']==0)
        a=band(parts(row,folder))
        label(x,128,title,24,True,teal if m=='bounded' else ink,limit=x+s)
        rect(x,y,s,s,'#0D2034')
        for t in range(0,s,12):
            rect(x+s//2,y+t,1,5,'#536578');rect(x+t,y+s//2,5,1,'#536578')
        points=np.rint(((a[:,:,:2]+512.)/1024.*(s-4)+[x+2,y+2])*scale).astype(int)
        for i,p in enumerate(points):
            g.line([tuple(t) for t in p],tone(a[i,:,2].mean()),width=3)
        bar=round(500/2.4/1024*(s-4))
        rect(x+15,y+s-25,bar+4,7,'#0D2034')
        rect(x+17,y+s-23,bar,3,'white')
        g.text(((x+17)*scale,(y+s-47)*scale),'0.5 mm',font=face(15*scale,True),
               fill='white',stroke_width=2*scale,stroke_fill='#0D2034')
    label(42,586,'XY projection, X to the right and Y downward. Dashed lines mark tile boundaries. Color indicates Z depth.',19,c=secondary)
    for j in range(154):rect(1442+j,595,1,11,tone(j/153*256.-128.))
    label(1378,585,'Near',17,c=secondary);label(1610,585,'Far',17,c=secondary)
    label(42,638,'Full-box measurements',26,True)
    cols=[54,417,612,815,1008,1224,1432,1680]
    for i,k in enumerate(('Search','Run 1 (s)','Run 2 (s)','Mean (s)','Pieces','Vertices','Path gap at 4')):
        label(cols[i],695,k,19,True,secondary,cols[i+1])
    for j,(m,title) in enumerate(zip(order,titles)):
        y=731+51*j
        rect(42,y,1636,49,'#D7EFE6' if m=='bounded' else '#FFFFFF')
        stats=calculated['mean'][m];trials=[r['command'] for r in calculated['jobs'] if r['method']==m]
        key='repeat_base' if m=='base' else 'cross_'+m
        gap=calculated['gaps'][key]['percent_gaps'][1]
        for i,k in enumerate((title,*['%.1f'%v for v in trials],'%.1f'%stats['command'],'%.1f'%stats['pieces'],
                              f"{stats['points']:,.1f}",'%.2f%%'%gap)):
            label(cols[i],y+8,k,21,m=='bounded',teal if m=='bounded' else ink,cols[i+1])
    label(42,956,'The timer covers the Python command with local CT, precomputed predictions and read logging. Means are over two runs in opposite order.',18,c=secondary)
    label(42,994,'The gap is the share of 3D length lacking an aligned path within four base voxels, pooled over both directions and all pairs against default.',18,c=secondary)
    label(42,1032,'The default row compares its two runs. Scheduling can change paths even within a method. The gap measures agreement between runs.',18,c=secondary)
    img.resize((w,h),Image.Resampling.LANCZOS).save(target)
if __name__=='__main__':
    assert __debug__
    raw=default_file('two')
    render(raw,read(D/'results.json'),D/'pages'/raw.stem,D/'connected.png')
