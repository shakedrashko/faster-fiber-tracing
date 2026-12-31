"""Draw views from the decoded polylines and times from the two uninstrumented repeats."""
from shape import *
from PIL import Image,ImageDraw
from draw import font
import functools
def view(item):
    reference=item['base']
    if not reference:return None
    q=np.concatenate(reference)
    center=q.mean(0)
    v=np.linalg.eigh(np.cov(q.T))[1][:,::-1]
    for j in range(3):
        if v[np.argmax(abs(v[:,j])),j]<0:v[:,j]*=-1
    axes=(q-center)@v
    low=axes.min(axis=0);high=axes.max(axis=0)
    ratio=min(296./max(1.,high[0]-low[0]),138./max(1.,high[1]-low[1]))
    def project(p):
        t=(p-center)@v
        return (t[:,:2]-(high+low)[:2]/2.)*ratio,float((t[:,2].mean()-low[2])/max(1.,high[2]-low[2]))
    return project
def figure(whole,summary,path):
    assert set(whole)==set(summary['sites']) and len(whole)==12
    S=2
    w=1590;h=1780
    bg='#f8fafc';dark='#10233b';dim='#405775';teal='#087766'
    img=Image.new('RGB',(w*S,h*S),bg)
    d=ImageDraw.Draw(img)
    fn=functools.lru_cache(None)(font)
    def text(x,y,t,size=18,c=dark,b=False,limit=1560):
        args=dict(font=fn(size*S,b),fill=c)
        assert (x*S+d.textlength(t,font=args['font']))<=limit*S,(t,x,limit)
        d.text((x*S,y*S),t,**args)
    def rect(x,y,a,b,c):d.rectangle((x*S,y*S,(x+a)*S,(y+b)*S),fill=c)
    def line(p,c,width=1):d.line([tuple(x) for x in np.round(p*S).astype(int)],fill=c,width=width*S)
    text(38,18,'Fiber tracing  /  Six additional scrolls',33,dark,True)
    text(38,71,'Two sites per scan, each with eight adjacent 128-voxel seed tiles. One tracking worker. Same CT and prediction blocks in each pair.',20,dim)
    for j,z in enumerate(('Lower site','Middle site')):
        left=38+j*767
        text(left,121,z,21,dark,True)
        text(left+230,121,'Upstream',20,dim)
        text(left+460,121,'Bounded search',20,teal)
        rect(left,160,731,2,'#c8d3df')
    for i,s in enumerate(sorted(summary['by_scan'])):
        y=176+i*246
        for j,k in enumerate(('low','middle')):
            name=s+'-'+k
            a=summary['sites'][name]
            project=view(whole[name])
            left=38+j*767
            text(left,y,s,21,dark,True)
            records=a['base']['records'];vertices=a['base']['vertices']
            text(left+194,y+2,f"{records:,} pieces   /   {vertices:,} vertices   /   8 of 8 pages identical",17,dim,False,left+731)
            for rank,m in enumerate(('base','bounded')):
                start=left+rank*375
                rect(start,y+36,356,168,'#101e30')
                if project:
                    lines=sorted((project(q) for q in whole[name][m]),key=lambda z:z[1])
                    for p,t in lines:
                        ink=tuple(int(a+(b-a)*t) for a,b in zip([67,166,247],[179,251,212]))
                        line(p+np.array([start+178,y+120]),ink,2)
                else:
                    assert not whole[name][m]
                    text(start+76,y+102,'No retained fibers',21,'#bccadb')
                tag='Upstream' if not rank else 'Bounded'
                text(start,y+206,tag,18,dim if not rank else teal,True)
                text(start+111,y+206,format(a[m]['wall'],'.2f')+' s',18,dark,True,start+250)
                if rank:
                    ratio=a['base']['wall']/a['bounded']['wall']
                    text(start+250,y+206,f'{ratio:.2f}x',19,teal,True,start+355)
    rect(38,1656,1498,2,'#c8d3df')
    text(38,1675,'Every panel shows its own measured output. Each pair shares a projection and scale, fitted to the upstream paths. Color represents depth.',19,dim)
    text(38,1711,'Time is the mean of two wall times per site, in opposite order. Local read and write included. Additional checks and inference excluded.',19,dim)
    text(38,1743,'An empty tile group still has eight serialized pages. Small timings on empty groups are sensitive to startup costs and machine load.',18,dim)
    img.resize((w,h),Image.Resampling.LANCZOS).save(path,optimize=True)
def main(src=None):
    f=selected() if src is None else P(src)
    d=read(f)
    whole=collect(d,D/'pages'/f.name.split('-measure')[0] if src is None else f.parent,src is not None)
    summary=summarize(d)
    for k,row in whole.items():
        require(summary['sites'][k]['bounded']['equal'] and summary['sites'][k]['bounded']['pages'],'mismatch')
        require(len(row['base'])==len(row['bounded']) and all(np.array_equal(a,b) for a,b in zip(row['base'],row['bounded'])),'paths')
    figure(whole,summary,D/'transfer.png' if src is None else f.parent/'transfer.png')
if __name__=='__main__':
    assert __debug__
    main(*sys.argv[1:])
