import sys,os,re,json
import pyewts; conv=pyewts.pyewts()
d=sys.argv[1]; outline=json.load(open(sys.argv[2])); first=int(sys.argv[3])
L=json.load(open(f'{d}/list.json'))
TIB=re.compile(r'[ༀ-࿿]')
def clean_line(l):
    l=l.strip()
    if not l: return ''
    if len(TIB.findall(l))<0.75*len(l.replace(' ','')):
        m=max(re.findall(r'[ༀ-࿿ ]+',l),key=len,default='')
        if len(m)<15 or m.count('་')<3: return ''
        l=m
    l=re.sub(r'[^ༀ-࿿ ]','',l); l=re.sub(r'[༠-༩]{4,}','',l); l=re.sub(r'[༽༼]','',l)
    l=re.sub(r'\s+',' ',l).strip()
    if len(l)<10 and l.count('་')<2: return ''
    return l
def score(s):  # fraction of syllables that look like real words
    syl=[x for x in re.split(r'[་།\s]+',s) if x]
    if not syl: return 0
    ok=sum(1 for x in syl if 1<=len(x)<=8 and re.fullmatch(r'[ཀ-ྼ]+',x))
    return ok/len(syl)*min(1,s.count('་')/max(1,len(s))*8)
pages=[]
for i,it in enumerate(L):
    n=i+1
    if n<first: continue
    fn=it['filename'].rsplit('.',1)[0]; raw=open(f'{d}/txt/{fn}.txt').read()
    t=len(TIB.findall(raw)); flat=re.sub(r'\s+',' ',raw)
    kind='text'
    if t<450 and re.search(r'གསུང་འབུམ|དཔལ་བརྩེགས',flat) and 'བཞུགས' in flat: kind='vollabel'
    elif t<450 and re.search(r'བཞུགས|ཞུགས',flat) and re.search(r'༄|༅',flat): kind='title'
    elif t<450 and re.search(r'བཞུགས|ཞུགས',flat) and score(flat)<0.5: kind='title'
    elif t<600 and score(flat)<0.35: kind='picture'
    pages.append((n,kind,[x for x in (clean_line(y) for y in raw.split('\n')) if x and (score(x)>=0.45 or re.fullmatch(r'[།༎\s༔]+',x))],flat))
items=[x for x in sorted([x for x in outline if x['page']],key=lambda x:x['page']) if not ('dkar chag' in x['label'] and x['page']<12)]
P={n:(k,lines,flat) for n,k,lines,flat in pages}
T={n:len(TIB.findall(flat)) for n,(k,lines,flat) in P.items()}
def ispic(n): return n in P and T[n]>=150 and score(P[n][2])<0.35
tps=[]
for it in items:
    p=it['page']; c=[n for n in range(p-1,p+6) if n in P and T[n]<200 and P[n][0]!='vollabel']
    pick=[n for n in c if ispic(n-1)] or [n for n in c if re.search('བཞུགས|ཞུགས',P[n][2])] or c[:1]
    tps.append(pick[0] if pick else None)
print('title pages',tps)
assert None not in tps
ends=[x['end'] for x in items]
works=[]
for i,(it,tp) in enumerate(zip(items,tps)):
    nxt=tps[i+1] if i+1<len(tps) else max(P)+1
    lines=[]
    for n in range(tp+1,nxt):
        k,l,flat=P[n]
        if k=='vollabel' or ispic(n) or (T[n]<200 and n==nxt-1 and score(flat)<0.35): continue
        def st(x): return re.sub(r'^.{0,10}?[༄༅][༄༅\s]*[།༎]?\s*[།༎]?\s*','',x) if re.match(r'^.{0,10}?[༄༅]',x) else x
        l=[st(x) if j<2 else x for j,x in enumerate(l)]
        lines+=l
    w={'title':conv.toUnicode(it['label'].strip('/ ').strip()),'title_page':tp,'ocr_title':P[tp][2].strip(),'body':''.join(lines),'outline':[it['page'],it['end']]}
    works.append(w); print(tp,it['page'],it['end'],len(w['body']),w['title'][:60],'|',w['ocr_title'][:60])
json.dump(works,open(f'{d}/works.json','w'),ensure_ascii=False)
