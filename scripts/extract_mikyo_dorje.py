import os,re,sys,json,glob
src=sys.argv[1]
vols={}
for f in sorted(glob.glob(os.path.join(src,'8thkarmapa0*.txt'))):
    if '.g2.' in f: continue
    cur=None
    for line in open(f,encoding='utf-8-sig'):
        line=line.strip()
        if not line: continue
        m=re.fullmatch(r'(\d+)-(\d+)([ab])',line)
        if m: cur=int(m[1]); vols.setdefault(cur,[]).append(('PAGE',line)); continue
        if cur is None: continue
        if re.search(r'[一-鿿]',line) or not re.search(r'[ༀ-࿿]',line): continue
        vols[cur].append(('T',line))
out={}
for v,items in sorted(vols.items()):
    lines=[t for k,t in items if k=='T']
    # duplicates check
    seen={};dup=0
    for t in lines:
        if len(t)>80: seen[t]=seen.get(t,0)+1
    dup=sum(c-1 for c in seen.values() if c>1)
    pages=sum(1 for k,_ in items if k=='PAGE')
    out[v]=lines
    print(v,'pages',pages,'lines',len(lines),'chars',sum(map(len,lines)),'dup-long-lines',dup)
    print('   first:',lines[0][:120]); print('   2nd:',lines[1][:160] if len(lines)>1 else '')
json.dump(out,open('/home/claude/k8/vols.json','w'),ensure_ascii=False)
