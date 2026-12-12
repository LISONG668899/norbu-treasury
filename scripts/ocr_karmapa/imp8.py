import os,re,sys,json
sys.path.insert(0,'/home/claude/norbu-treasury/scripts')
from import_dt_collection import write_text, fix_title, ROOT
BASE='ཀ ཁ ག ང ཅ ཆ ཇ ཉ ཏ ཐ ད ན པ ཕ བ མ ཙ ཚ ཛ ཝ ཞ ཟ འ ཡ ར ལ ཤ ས ཧ ཨ'.split()
LETTERS=BASE+[b+'ི' for b in BASE]
pre='gsung-bum/mikyo-dorje-sungbum'
vol=int(sys.argv[1]); fv=int(sys.argv[2]); works=json.load(open(sys.argv[3])); titles=json.load(open(sys.argv[4])) if len(sys.argv)>4 else None
V=json.load(open('/home/claude/ocr/vocab.json'))
def fixsyl(m):
    x=m.group(0)
    if V.get(x,0)>=3: return x
    best=None
    for a,b in (('ེ','ི'),('ི','ེ'),('ུ','ུ')):
        if a in x:
            for i in [k for k,ch in enumerate(x) if ch==a]:
                c=x[:i]+b+x[i+1:]
                if V.get(c,0)>=50 and (best is None or V[c]>V[best]): best=c
    return best or x
def spell(b): return re.sub(r'[\u0f40-\u0fbc]+',fixsyl,b)
FIX=[(r'(?<=[ཀ-ྼ])འེ(?=[་།\s])','འི'),(r'(?<![ཀ-ྼ])ཉེད(?=[་།\s])','ཉིད'),(r'(?<![ཀ-ྼ])ཞེང(?=[་།\s])','ཞིང'),(r'(?<![ཀ-ྼ])འདེ(?=[་།\s])','འདི')]
def syl_ok(t):
    syl=[x for x in re.split(r'[་།\s]+',t) if x]
    return syl and all(V.get(x,0)>=50 for x in syl)
def best(w):
    m=re.search(r'[༄༅][༄༅།\s]*([^༄༅]{6,400}?)\s*(?:ཞེས་བྱ་བ་)?[བག]?ཞུགས',w.get('ocr_title',''))
    if m:
        t=spell(m.group(1).strip(' །་'))
        if syl_ok(t) and len(t)>=0.8*len(w['title']): return t
    return w['title']
for i,w in enumerate(works,1):
    b=w['body']
    for a,c in FIX: b=re.sub(a,c,b)
    b=spell(b)
    t=titles[i-1] if titles else best(w)
    t=re.sub(r'\s*༼[^༽]{0,6}༽\s*','',t)
    write_text(os.path.join(ROOT,'texts',pre,f'v{fv:02d}',f'{i:03d}.md'),fix_title(t),i,b)
d=os.path.join(ROOT,pre,f'v{fv:02d}'); os.makedirs(d,exist_ok=True)
open(os.path.join(d,'index.md'),'w').write(f'---\nlayout: page\ntitle: {LETTERS[fv-1]}\n# 第 {fv} 函（{len(works)} 篇）：《ཀརྨ་པ་སྐུ་ཕྲེང་རིམ་བྱོན་གྱི་གསུང་འབུམ་ཕྱོགས་བསྒྲིགས》第 {vol} 函（BDRC W3PD1288 影印，tesseract OCR，未校勘）；清单存放在 R2，来自 texts/{pre}/v{fv:02d}/\nsearch: false\ncatalog:\n  style: list\n  texts: {pre}/v{fv:02d}\n---\n\n<Catalog />\n')
base=os.path.join(ROOT,pre)
vols=sorted(int(x[1:]) for x in os.listdir(base) if re.fullmatch(r'v\d\d',x))
items=''.join(f'    - title: {LETTERS[v-1]}\n      link: /{pre}/v{v:02d}/\n' for v in vols)
open(os.path.join(base,'index.md'),'w').write(f"---\nlayout: page\ntitle: ཀརྨ་པ་མི་བསྐྱོད་རྡོ་རྗེའི་གསུང་འབུམ།\n# 底本：《ཀརྨ་པ་སྐུ་ཕྲེང་རིམ་བྱོན་གྱི་གསུང་འབུམ་ཕྱོགས་བསྒྲིགས》（དཔལ་བརྩེགས，约2013）第 41–81 函，BDRC W3PD1288 影印本 OCR，未校勘；只收藏文\nsearch: false\ncatalog:\n  style: shrine\n  items:\n{items}---\n\n<Catalog />\n")
print(vols,len(works))
