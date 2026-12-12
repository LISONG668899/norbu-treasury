# leaf-item splitter: uses outline leaf nodes (page ranges) and splits shared pages at the last ༄/༈ marker
import sys,os,re,json
import pyewts; conv=pyewts.pyewts()
def J(parts):
    o=''
    for x in parts:
        x=x.strip()
        if not x: continue
        o=x if not o else (o+x if o.endswith('་') else o+' '+x)
    return o
d=sys.argv[1]; outline=json.load(open(sys.argv[2]))
L=json.load(open(f'{d}/list.json')); N=len(L)
TIB=re.compile(r'[ༀ-࿿]')
exec(open('/home/claude/ocr/build3.py').read().split("pages=[]")[0].split("L=json.load")[1].split('\n',1)[1])  # clean_line, score
def raw(n): return open(f"{d}/txt/{L[n-1]['filename'].rsplit('.',1)[0]}.txt").read()
P={}
for n in range(1,N+1):
    r=raw(n); flat=re.sub(r'\s+',' ',r); t=len(TIB.findall(r))
    kind='text'
    if t<450 and re.search(r'གསུང་འབུམ|དཔལ་བརྩེགས|རྒྱ་གཞུང',flat) and re.search(r'བཞུགས|ཞུགས',flat) and re.search(r'པོད|ཀ་པ|ཁ་པ|ག་པ|ང་པ|ཅ་པ|ཆ་པ|ཇ་པ|ཨ་པ|དཔལ་བརྩེགས',flat): kind='vollabel'
    elif t<200: kind='short'
    elif score(flat)<0.35: kind='picture'
    lines=[x for x in (clean_line(y) for y in r.split('\n')) if x and (score(x)>=0.45 or re.fullmatch(r'[།༎\s༔]+',x))]
    def st(x): return re.sub(r'^.{0,10}?[༄༅][༄༅\s]*[།༎]?\s*[།༎]?\s*','',x) if re.match(r'^.{0,10}?[༄༅]',x) else x
    lines=[st(x) if j<2 else x for j,x in enumerate(lines)]
    P[n]=(kind,lines,flat,t)
ids={x['id'] for x in outline}
leaves=[x for x in outline if x['page'] and not any(p in ids for p in x['parts']) and not ('dkar chag' in x['label'] and ((x['end'] or x['page'])-x['page'])<20)]
# drop containers that cover other leaves
leaves=sorted(leaves,key=lambda x:(x['page'],x['end'] or x['page'],x['idx']))
for _i,_x in enumerate(leaves):
    if not _x['end']:
        _nx=[y['page'] for y in leaves[_i+1:] if y['page']>_x['page']]
        _x['end']=(_nx[0]-1) if _nx else len(json.load(open(f'{d}/list.json')))
shared=sum(1 for i in range(1,len(leaves)) if leaves[i]['page']<=(leaves[i-1]['end'] or leaves[i-1]['page']))
whole=len(leaves)>40 and shared/len(leaves)>0.3
if whole:
    cont=[x for x in outline if x['page'] and any(p in ids for p in x['parts'])]
    cont=max(cont,key=lambda x:(x['end'] or 0)-x['page'])
    print('WHOLE mode:',cont['label'],len(leaves),'leaves',shared,'shared')
    leaves=[cont]
works=[]
for i,it in enumerate(leaves):
    s,e=it['page'],it['end'] or it['page']
    prev_end=leaves[i-1]['end'] if i else None; nxt=leaves[i+1] if i+1<len(leaves) else None
    body=[];title_page=None
    for n in range(s,min(e,N)+1):
        k,lines,flat,t=P[n]
        if k in('vollabel','picture'): continue
        if k=='short' and re.search(r'བཞུགས|ཞུགས',flat) and n<=s+1 and score(flat)>0: title_page=n; continue
        if n==s and t<250 and (e-s)>=1: title_page=title_page or n; continue   # title page (single-line box), OCR usually garbled
        txt=J(lines)
        if n==s and prev_end==s:       # shared first page: take from last section marker
            m=list(re.finditer(r'[༄༈]',txt)); txt=txt[m[-1].start():] if m else ''
        if nxt and n==e and nxt['page']==e:  # shared last page: cut before last marker
            m=list(re.finditer(r'[༄༈]',txt)); txt=txt[:m[-1].start()] if m else txt
        body.append(txt)
    b=J(body)
    b=re.sub(r'^[༄༅༈\s།]+','',b)
    w={'title':conv.toUnicode(it['label'].strip('/ ').strip()),'ocr_title':P[title_page][2] if title_page else '','body':b,'outline':[s,e],'idx':it['idx']}
    if len(b)<30: print('EMPTY',it['idx'],s,e,w['title'][:50]); 
    works.append(w)
print(len(works),'works; chars',sum(len(w['body']) for w in works))
json.dump(works,open(f'{d}/works.json','w'),ensure_ascii=False)
