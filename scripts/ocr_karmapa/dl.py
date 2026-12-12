import json,subprocess,os,sys,time
m=json.load(open('/home/claude/bdrc/volmap.json'))
for v in range(int(sys.argv[1]),int(sys.argv[2])+1):
    ig=m[str(v)]; d=f'/home/claude/k7img/v{v:02d}'; os.makedirs(d,exist_ok=True)
    lj=f'{d}/list.json'
    if not os.path.exists(lj):
        subprocess.run(['curl','-sS','-m','60','-o',lj,f'https://iiifpres.bdrc.io/il/v:bdr:{ig}'])
    L=json.load(open(lj))
    for it in L:
        fn=it['filename']; out=f"{d}/{fn.rsplit('.',1)[0]}.png"
        if os.path.exists(out) and os.path.getsize(out)>1000: continue
        for k in range(3):
            r=subprocess.run(['curl','-sS','-m','60','-f','-o',out,f'https://iiif.bdrc.io/bdr:{ig}::{fn}/full/max/0/default.png'])
            if r.returncode==0: break
            time.sleep(3)
    print(v,len(L),flush=True)
