# stream splitter for miscellany volumes: item starts on shared pages located at section markers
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
src=open('/home/claude/ocr/build4.py').read()
exec(src[src.index("L=json.load"):src.index("ids={x['id']")])   # builds P
ids={x['id'] for x in outline}
leaves=sorted([x for x in outline if x['page'] and not any(p in ids for p in x['parts']) and not ('dkar chag' in x['label'] and ((x['end'] or x['page'])-x['page'])<20)],key=lambda x:(x['page'],x['idx']))
for _i,_x in enumerate(leaves):
    if not _x['end']:
        _nx=[y['page'] for y in leaves[_i+1:] if y['page']>_x['page']]
        _x['end']=(_nx[0]-1) if _nx else len(json.load(open(f'{d}/list.json')))
S='';off={}
first=leaves[0]['page']; last=max((x['end'] or x['page']) for x in leaves)
for n in range(first,last+2):
    sep='' if (not S or S.endswith('་')) else ' '
    off[n]=len(S)+len(sep)
    if n>last or n not in P: continue
    k,lines,flat,t=P[n]
    if k in('vollabel','picture'): continue
    if k=='short' and re.search(r'བཞུགས|ཞུགས',flat) and score(flat)>0: continue
    tx=J(lines)
    if tx: S+=sep+tx
MK=re.compile(r'[༄༈]|རྒྱ་གར་སྐད')
starts=[];merged=0
for i,it in enumerate(leaves):
    p=it['page']; a,b=off[p],off.get(p+1,len(S))
    if i and leaves[i-1]['page']<=p<= (leaves[i-1]['end'] or leaves[i-1]['page']):
        prev=[s for s in starts if s is not None]; lo=max(a,(prev[-1] if prev else 0)+20)
        m=MK.search(S,lo,b)
        if m: starts.append(m.start())
        else: starts.append(None); merged+=1
    else: starts.append(a)
works=[]
for i,it in enumerate(leaves):
    if starts[i] is None: continue
    j=i+1
    while j<len(leaves) and starts[j] is None: j+=1
    e=starts[j] if j<len(leaves) else len(S)
    body=re.sub(r'^[༄༅༈\s།]+','',S[starts[i]:e]).strip()
    works.append({'title':conv.toUnicode(it['label'].strip('/ ').strip()),'ocr_title':'','body':body,'idx':it['idx'],'merged':j-i-1})
print(len(leaves),'leaves ->',len(works),'works; merged',merged,'; chars',sum(len(w['body']) for w in works))
json.dump(works,open(f'{d}/works.json','w'),ensure_ascii=False)
