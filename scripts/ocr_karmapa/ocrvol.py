import sys,os,json,subprocess,numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
d=sys.argv[1]; L=json.load(open(f'{d}/list.json'))
os.makedirs(f'{d}/txt',exist_ok=True)
def box(a):
    h,w=a.shape; c=a.sum(0); r=a.sum(1)
    v=[x for x in range(w) if c[x]>0.6*h]; hh=[y for y in range(h) if r[y]>0.4*w]
    l=max([x for x in v if x<w*0.2],default=None); rt=min([x for x in v if x>w*0.8],default=None)
    t=max([y for y in hh if y<h*0.2],default=None); b=min([y for y in hh if y>h*0.85],default=None)
    l=(l+6) if l is not None else 0; rt=(rt-6) if rt is not None else w
    t=(t+4) if t is not None else 0; b=(b-3) if b is not None else h
    return (l,t,rt,b)
def job(it):
    fn=it['filename'].rsplit('.',1)[0]; out=f'{d}/txt/{fn}.txt'
    if os.path.exists(out): return
    im=Image.open(f'{d}/{fn}.png').convert('L'); a=np.array(im)<128
    bx=box(a) if im.width>im.height*3 else None
    if bx: im=im.crop(bx)
    p=f'/tmp/o_{fn}.png'; im.save(p)
    r=subprocess.run(['tesseract',p,'-','--tessdata-dir','/home/claude/td','-l','bod','--psm','6'],capture_output=True,text=True,env={**os.environ,'OMP_THREAD_LIMIT':'1'})
    open(out,'w').write(r.stdout); os.remove(p)
with ThreadPoolExecutor(2) as ex: list(ex.map(job,L))
print('done',len(L))
# second pass: pages with too little text -> OCR whole image (title pages with inner box)
import re
for it in L:
    fn=it['filename'].rsplit('.',1)[0]; out=f'{d}/txt/{fn}.txt'
    s=open(out).read()
    if len(re.findall('[ༀ-࿿]',s))<40:
        im=Image.open(f'{d}/{fn}.png').convert('L'); w,h=im.size
        im=im.crop((int(w*0.12),int(h*0.15),int(w*0.88),int(h*0.85)))
        p=f'/tmp/o2_{fn}.png'; im.save(p)
        r=subprocess.run(['tesseract',p,'-','--tessdata-dir','/home/claude/td','-l','bod','--psm','6'],capture_output=True,text=True)
        if len(re.findall('[ༀ-࿿]',r.stdout))>len(re.findall('[ༀ-࿿]',s)): open(out,'w').write(r.stdout)
        os.remove(p)
print('pass2 done')
