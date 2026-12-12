import sys,os,re,glob,time
sys.argv=[sys.argv[0]]+sys.argv[1:]
vols=[int(x) for x in sys.argv[1:]]
sys.path.insert(0,'/home/claude/ocrm')
import fast
def norm(t):
    t=re.sub(r'^\s*༄[༅།༎\s]*','༄༅། །',t)
    t=t.replace('༎','། །')
    t=re.sub(r'(?<=[^\s།])།(?=[\u0f40-\u0fbc༄༈])','། ',t)
    t=re.sub(r'།།','། །',t)
    return t
for v in vols:
    d=f'/home/claude/k7img/v{v}'; od=d+'/txt_wb'; os.makedirs(od,exist_ok=True)
    fs=sorted(glob.glob(d+'/*.png')); t0=time.time(); n=0
    fast.COUNTS.clear()
    for p in fs:
        o=os.path.join(od,os.path.basename(p)[:-4]+'.txt')
        if os.path.exists(o): continue
        try: L=fast.ocr_page(p)
        except Exception as e: L=[]; print('ERR',p,e,flush=True)
        open(o+'.tmp','w').write('\n'.join(norm(x) for x in L)); os.replace(o+'.tmp',o); n+=1
    print(f'v{v} done {n} pages {time.time()-t0:.0f}s fast={fast.STATS["fast"]} full={fast.STATS["full"]}',flush=True)
    open(od+'/.done','w').write('ok')
