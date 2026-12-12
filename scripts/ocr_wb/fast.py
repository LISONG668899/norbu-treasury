import sys
sys.path.insert(0,'/home/claude/ocrm/stubs'); sys.path.insert(0,'/home/claude/buda-base/tibetan-ocr-app')
import os,time,cv2,numpy as np
os.chdir('/home/claude/buda-base/tibetan-ocr-app')
from BDRC.Utils import import_local_model, get_platform
from BDRC.Inference import OCRInference
import pyewts
CONV=pyewts.pyewts()
M=import_local_model('/home/claude/ocrm/Woodblock2b')
OCR=OCRInference(get_platform(), M.config)

def runs(mask):
    out=[];s=None
    for i,v in enumerate(mask):
        if v and s is None: s=i
        if not v and s is not None: out.append((s,i)); s=None
    if s is not None: out.append((s,len(mask)))
    return out

LAST={'h':[]}
PRIOR={}
def lines(img):
    g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
    b=(g<160).astype(np.uint8)*255
    H,W=b.shape
    hl=cv2.morphologyEx(b,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(W//6,1)))
    vl=cv2.morphologyEx(b,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(1,H//3)))
    t=cv2.subtract(b,cv2.bitwise_or(hl,vl))
    # text area: widest gap between vertical rules
    vc=np.where(vl.sum(0)>0)[0]
    xs=[0]+list(vc)+[W]; best=(0,W)
    gaps=[(xs[i],xs[i+1]) for i in range(len(xs)-1) if xs[i+1]-xs[i]>5]
    if gaps: best=max(gaps,key=lambda a:a[1]-a[0])
    x0,x1=best
    hr=np.where(hl[:,x0:x1].sum(1)>0)[0]
    ys=[0]+list(hr)+[H]; yg=[(ys[i],ys[i+1]) for i in range(len(ys)-1) if ys[i+1]-ys[i]>5]
    y0,y1=max(yg,key=lambda a:a[1]-a[0]) if yg else (0,H)
    sub=t[y0:y1,x0:x1]
    sub=cv2.morphologyEx(sub,cv2.MORPH_OPEN,np.ones((2,2),np.uint8))
    prof=(sub>0).sum(1).astype(float)
    prof=np.convolve(prof,np.ones(5)/5,'same')
    thr=max(3,0.10*np.percentile(prof,95))
    bands=[r for r in runs(prof>thr) if r[1]-r[0]>=8]
    if not bands: return []
    hs=np.array([r[1]-r[0] for r in bands],float)
    P=np.percentile(hs,75); core=hs[(hs>=0.6*P)&(hs<=1.4*P)]
    Lh=float(np.median(core)) if len(core) else float(np.median(hs))
    pri=PRIOR.get('L')
    if pri and Lh>1.6*pri: Lh=pri
    # merge interior tiny fragments into nearer neighbour
    bands=[list(r) for r in bands]
    i=0
    while i<len(bands):
        h=bands[i][1]-bands[i][0]
        if h<0.5*Lh and 0<i<len(bands)-1:
            gp=bands[i][0]-bands[i-1][1]; gn=bands[i+1][0]-bands[i][1]
            if gp<=gn: bands[i-1][1]=bands[i][1]
            else: bands[i+1][0]=bands[i][0]
            del bands[i]; continue
        i+=1
    while bands and bands[0][1]-bands[0][0]<0.72*Lh: bands=bands[1:]
    while bands and bands[-1][1]-bands[-1][0]<0.72*Lh: bands=bands[:-1]
    out=[]
    for s,e in bands:
        h=e-s
        n=max(1,round(h/Lh)) if h>1.6*Lh else 1
        if n>1:
            cuts=[s]; w=max(2,int(Lh/3))
            for k in range(1,n):
                c=s+k*h//n; lo=max(s+1,c-w); hi=min(e-1,c+w)
                c=lo+int(np.argmin(prof[lo:hi])) if hi>lo else c; cuts.append(c)
            cuts.append(e); out+=[(cuts[j],cuts[j+1]) for j in range(n)]
        else: out.append((s,e))
    if out and 4<=len(out)<=8:
        hh=sorted(e-s for s,e in out); PRIOR['L']=hh[len(hh)//2] if not pri else 0.8*pri+0.2*hh[len(hh)//2]
    LAST['h']=[e-s for s,e in out]
    res=[]
    for i,(s,e) in enumerate(out):
        h=e-s; ps=int(h*0.35)
        top=max(0,s-ps) if i==0 else max((out[i-1][1]+s)//2, s-ps)
        bot=min(len(prof),e+ps) if i==len(out)-1 else min((e+out[i+1][0])//2, e+ps)
        cols=np.where((sub[top:bot]>0).sum(0)>0)[0]
        if len(cols)==0: continue
        a,bx=max(0,cols[0]-10),min(sub.shape[1],cols[-1]+10)
        res.append(img[y0+top:y0+bot, x0+a:x0+bx])
    return res

from collections import Counter
COUNTS=Counter()
PIPE=None
def full_lines(img):
    global PIPE
    from BDRC.Inference import OCRPipeline
    from BDRC.Data import Encoding, LineDetectionConfig
    if PIPE is None:
        PIPE=OCRPipeline(get_platform(), M.config, LineDetectionConfig(model_file="Models/Lines/PhotiLines.onnx", patch_size=512))
    st,res=PIPE.run_ocr(image=img,k_factor=2.5,bbox_tolerance=3.0,merge_lines=False,use_tps=False,target_encoding=Encoding.Unicode)
    return [l.text for l in res[2]] if st.name=='SUCCESS' else []
STATS={'fast':0,'full':0}
def ocr_page(path):
    img=cv2.imread(path); out=[]
    L=lines(img); hs=LAST['h']
    ref=PRIOR.get('L') or (sorted(hs)[len(hs)//2] if hs else 0)
    bad=(not hs) or len(L)>9 or any(h<0.65*ref or h>1.45*ref for h in hs)
    if bad:
        STATS['full']+=1
        out=[u for u in full_lines(img) if len([c for c in u if '\u0f40'<=c<='\u0fbc'])>=6]
        COUNTS[len(out)]+=1
        return out
    STATS['fast']+=1
    COUNTS[len(L)]+=1
    for li in L:
        p=OCR.run(li).strip().replace('§',' ')
        u=CONV.toUnicode(p)
        letters=[c for c in u if '\u0f40'<=c<='\u0fbc']
        if len(letters)<6 or letters.count('ཨ')>0.3*len(letters): continue
        out.append(u)
    return out

if __name__=='__main__':
    od=sys.argv[1]; os.makedirs(od,exist_ok=True)
    for p in sys.argv[2:]:
        t=time.time(); L=ocr_page(p)
        open(os.path.join(od,os.path.basename(p)[:-4]+'.txt'),'w').write('\n'.join(L))
        print(os.path.basename(p),round(time.time()-t,2),len(L),flush=True)
