import os,re,sys,json,glob
sys.path.insert(0,'/home/claude/norbu-treasury/scripts')
from import_dt_collection import write_text, fix_title, ROOT, LETTERS
d=json.load(open('/home/claude/k8/vols.json'))
N=sys.argv[1]  # nitartha dir
def join(lines):
    out=''
    for l in lines:
        l=l.strip()
        if not l: continue
        out+= l if (not out or out.endswith(('་','༌'))) else ' '+l
    return re.sub(r'\s+',' ',out)
MADH='དབུ་མ་ལ་འཇུག་པའི་རྣམ་བཤད་དཔལ་ལྡན་དུས་གསུམ་མཁྱེན་པའི་ཞལ་ལུང་དྭགས་བརྒྱུད་གྲུབ་པའི་ཤིང་རྟ།'
KOSH='ཆོས་མངོན་པའི་མཛོད་ཀྱི་འགྲེལ་པ་རྒྱས་པར་སྤྲོས་པ་གྲུབ་བདེའི་དཔྱིད་འཇོ།'
PRAJ='ཤེས་རབ་ཀྱི་ཕ་རོལ་ཏུ་ཕྱིན་པའི་ལུང་ཆོས་མཐའ་དག་གི་བདུད་རྩིའི་སྙིང་པོར་གྱུར་པ་གང་ལ་ལྡན་པའི་གཞི་རྗེ་བཙུན་མཆོག་ཏུ་དགྱེས་པར་ངལ་གསོ་བའི་ཡོངས་འདུ་ས་བརྟོལ་གྱི་ལྗོན་པ་རྒྱས་པ།'
VIN='འདུལ་བ་མདོ་རྩ་བའི་རྒྱ་ཆེར་འགྲེལ་སྤྱིའི་དོན་མཐའ་དཔྱད་དང་བསྡུས་དོན་ས་བཅད་དང་འབྲུ་ཡི་དོན་མཐར་ཆགས་སུ་གཉེར་བ་བཅས་འཛམ་བུའི་གླིང་གསལ་བར་བྱེད་པའི་རྒྱན་ཉི་མའི་དཀྱིལ་འཁོར།'
one,two=' གླེགས་བམ་དང་པོ།',' གླེགས་བམ་གཉིས་པ།'
titles={1:MADH,2:KOSH+one,3:KOSH+two,4:PRAJ+one,5:PRAJ+two,6:VIN+one,7:VIN+two}
pre='gsung-bum/mikyo-dorje'
vols=[]
for v in range(1,8):
    write_text(os.path.join(ROOT,'texts',pre,f'v{v:02d}','001.md'),titles[v],1,join(d[str(v)])); vols.append(v)
def nit(code):
    fs=sorted(f for f in glob.glob(os.path.join(N,code,f'{code}_*.txt')) if re.search(r'_\d+\.txt$',f))
    lines=[]
    for f in fs:
        for l in open(f,encoding='utf-8-sig'):
            l=l.strip()
            if l and re.search(r'[ༀ-࿿]',l) and not re.search(r'[一-鿿A-Za-z]',l): lines.append(l)
    # drop immediately repeated lines (title printed twice)
    out=[]
    for l in lines:
        if out and out[-1]==l: continue
        out.append(l)
    return out,len(fs)
for v,code,t in [(8,'K805','སོ་སོར་ཐར་པའི་མདོའི་འགྲེལ་པ་རིན་ཆེན་འབྱུང་གནས།'),(9,'K835','ཕྱག་རྒྱ་ཆེན་པོའི་སྒྲོས་འབུམ།')]:
    lines,n=nit(code); body=join(lines)
    write_text(os.path.join(ROOT,'texts',pre,f'v{v:02d}','001.md'),t,1,body); vols.append(v); print(code,n,'files',len(body))
base=os.path.join(ROOT,pre); os.makedirs(base,exist_ok=True)
items=''.join(f'    - title: {LETTERS[v-1]}\n      link: /{pre}/v{v:02d}/\n' for v in vols)
open(os.path.join(base,'index.md'),'w').write(f"---\nlayout: page\ntitle: ཀརྨ་པ་མི་བསྐྱོད་རྡོ་རྗེའི་གསུང་འབུམ།\n# 第 1–7 函：Adarshah 8thkarmapa 录入本（古文新映整理，去掉中文科判与页码）；第 8–9 函：Nitartha 录入本《སོ་སོར་ཐར་པའི་མདོའི་འགྲེལ་པ》《ཕྱག་རྒྱ་ཆེན་པོའི་སྒྲོས་འབུམ》（胜义图书馆整理本，只取藏文原文）；只收藏文\nsearch: false\ncatalog:\n  style: shrine\n  items:\n{items}---\n\n<Catalog />\n")
for v in vols:
    dd=os.path.join(base,f'v{v:02d}'); os.makedirs(dd,exist_ok=True)
    open(os.path.join(dd,'index.md'),'w').write(f'---\nlayout: page\ntitle: {LETTERS[v-1]}\n# 第 {v} 函（1 篇）：清单存放在 R2，来自 texts/{pre}/v{v:02d}/\nsearch: false\ncatalog:\n  style: list\n  texts: {pre}/v{v:02d}\n---\n\n<Catalog />\n')
print(vols)
