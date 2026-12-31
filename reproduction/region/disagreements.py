"""Map unmatched path length on the entire 64-tile region, rechecking the stored distances."""
from figure import raw_path,minutes
from searches import *
from geometry import geometry as paths
from plot import face
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
N=1000

def project(a,b,observed):
    p,t,w=paths.sample(a,1.)
    start,direction,length=b
    ref=cKDTree(start+direction*length[:,None]*.5)
    dist=np.full(len(p),np.inf)
    for j in range(0,len(p),30000):
        matches=cKDTree(p[j:j+30000]).sparse_distance_matrix(ref,8.000001+length.max()/2,output_type='coo_matrix')
        i,k=matches.row+j,matches.col
        keep=abs(np.einsum('ij,ij->i',t[i],direction[k]))>=.80
        i,k=i[keep],k[keep]
        delta=p[i]-start[k]
        s=np.clip(np.einsum('ij,ij->i',delta,direction[k]),0.,length[k])
        np.minimum.at(dist,i,np.linalg.norm(delta-s[:,None]*direction[k],axis=1))
    assert same(w.sum(),observed[0])
    for v,tot in zip([1.,4.,8.],observed[1:]):
        assert same(w[dist>v+1.e-8].sum(),tot)
    ij=np.floor((p[:,:2]-np.array(BOX[0][:2]))*(N/2048.)).astype(int).clip(0,N-1)
    area=(ij[:,1]*N+ij[:,0])
    def grid(weight):
        return np.bincount(area,weights=weight,minlength=N*N).reshape(N,N)
    return grid(w),grid(w*(dist>4.00000001))

def image(samples,expected):
    total=np.zeros((N,N))
    gap=np.zeros_like(total)
    for a,b,obs in samples:
        for u,v,side in [(a,b,'forward'),(b,a,'backward')]:
            x,y=project(u,v,obs[side])
            total+=x
            gap+=y
    assert same(gap.sum()/total.sum(),expected)
    total/=2*len(samples)
    gap/=2*len(samples)
    from scipy.ndimage import gaussian_filter
    def mix(layer,col,weight):
        return layer+(np.array(col)-layer)*weight[:,:,None]
    layer=mix(np.array([13.,34.,46.]),[69,99,115],np.minimum(gaussian_filter(total,.52)/1.9,1.))
    layer=mix(layer,[255,179,83],np.minimum(gaussian_filter(gap,.97)/.18,1.))
    return Image.fromarray(np.uint8(np.rint(layer)))

def panels(target):
    record=read(TARGET)
    results=summarize(record)
    assert results==record['result']
    f,q=get('base')
    u,_=get('limited')
    full={i:raw_path(f,r) for i,r in enumerate(f['rows'])}
    cap={i:raw_path(u,u['rows'][i]) for i in REF}
    upstream=q['observations']['repeat_reference']['paths']['1.0']
    patched=q['observations']['cross']['paths']['1.0']
    limited=record['observations']['capped_upstream']
    groups=[
        ('Upstream full, repeated','full_repeat',f['result']['paired']['command']['original'],
         [(full[1],full[2],upstream['01-02'])]),
        ('Patched full','full_patched',f['result']['paired']['command']['extended'],
         [(full[i],full[j],patched[f'{i:02d}-{j:02d}']) for i,j in itertools.product(REF,NEW)]),
        ('Upstream capped','capped_upstream',u['result']['paired']['command']['original'],
         [(full[i],cap[j],limited[f'{i}-{j}']['paths']['1.0']) for i,j in itertools.product(REF,REF)])]
    W,H=1664,990
    img=Image.new('RGB',(2*W,2*H),'#F5F7F6')
    d=ImageDraw.Draw(img)
    ink='#102F36'
    sub='#405C60'
    def text(x,y,line,size=22,color=ink,bold=False,end=W-36):
        font=face(2*size,bold)
        assert x+d.textlength(line,font=font)/2<end,line
        d.text((2*x,2*y),line,font=font,fill=color)
    text(40,22,'Which paths change relative to the original full search?',38,ink,True)
    text(42,82,'PHercParis4    /    The same 4.92 mm cube in every panel. Orange marks unmatched path length within the full depth.',24,sub)
    for i,(label,k,elapsed,samples) in enumerate(groups):
        x=42+540*i
        stats=results[k]
        gap=stats['gaps'][1]
        text(x,151,label,28,ink,True,x+500)
        text(x,203,minutes(elapsed)+' mean run time',22,sub,False,x+500)
        panel=image(samples,gap)
        img.paste(panel,(2*x,502))
        d.rectangle((2*x,2*751,2*x+1000,2*766),fill='#E2E9EA')
        d.rectangle((2*x,2*751,2*x+round(1000*gap/.02),2*766),fill='#B76215')
        text(x,783,f'{gap:.3%} unmatched',27,ink,True,x+500)
        if 'ranges' in stats:
            low,high=stats['ranges'][0]
            line=f'Four comparisons from {low:.3%} to {high:.3%}'
        else:line='One pair of upstream runs'
        text(x,829,line,20,sub,False,x+500)
        print(k,gap,flush=True)
    d.line((84,1784,2*W-84,1784),fill='#C4D4D4',width=3)
    text(42,908,'A match needs a similar direction and a distance of at most four voxels (9.6 micrometers) in 3D. Both directions count.',22,sub)
    text(42,945,'The maps project through the cube. Brightness shows mean unmatched length per pixel on a common scale. Bars run from 0 to 2%.',21,sub)
    img.resize((W,H),Image.Resampling.LANCZOS).save(target)

if __name__=='__main__':
    assert __debug__
    panels(D/'disagreements.png')
