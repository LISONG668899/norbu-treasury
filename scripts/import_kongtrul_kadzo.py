#!/usr/bin/env python3
# 蒋贡康楚《广大教藏》帕罗版（BDRC W21808）DharmaDownload 录入本导入：先把各卷 ZIP 里的 docx/rtf 抽成 /home/claude/kgz/all.json（rtf 经 soffice 转 txt），再写 texts/gsung-bum/kongtrul-kadzo/。去掉 ༼N༽ 页码；无“……བཞུགས་སོ”篇题的，从篇首猜题。
sys.path.insert(0,'/home/claude/norbu-treasury/scripts')
from import_dt_collection import write_text, fix_title, ROOT, LETTERS
from import_opf_collection import HEAD
data=json.load(open('/home/claude/kgz/all.json'))
prefix='gsung-bum/kongtrul-kadzo'
def guess(body):
    head=body[:800]
    m=re.search(r'([^།༄༅]{6,200}?)(?:ཞེས་བྱ་བ་?|བཞུགས་སོ|བཞུགས)[།\s]',head)
    if m: return fix_title(m.group(1).strip())
    for seg in re.split(r'[།༎]+',re.sub(r'^[༄༅།\s]+','',head)):
        seg=seg.strip()
        if seg.count('་')>=5 and not re.match(r'(ན་མ|ཨོཾ|ཧཱུྃ|ཤྲཱི|རཾ་ཡཾ)',seg): return fix_title(seg[:120])
    return fix_title(re.split(r'[།༎]',re.sub(r'^[༄༅།\s]+','',head))[0][:120])
count={};nohead=[]
for e in data:
    v=e['v']
    body=' '.join(e['paras']).replace('\xa0',' ')
    body=re.sub(r'༼[༠-༩0-9]+༽','',body)
    body=re.sub(r'\s+',' ',body).strip()
    if len(body)<20: print('empty',e['f']);continue
    m=HEAD.match(body)
    if m: title=fix_title(m.group(1))
    elif 'karchag' in e['f'] or 'dkar chag' in e['f'] or body.startswith('འཇམ་མགོན་ཀོང་སྤྲུལ་རྒྱ་ཆེན་བཀའ་མཛོད'): title='དཀར་ཆག'
    else:
        title=guess(body); nohead.append((e['f'],title))
    n=count.get(v,0)+1;count[v]=n
    write_text(os.path.join(ROOT,'texts',prefix,f'v{v:02d}',f'{n:03d}.md'),title,n,body)
vols=sorted(count.items())
base=os.path.join(ROOT,prefix);os.makedirs(base,exist_ok=True)
items=''.join(f'    - title: {LETTERS[v-1]}\n      link: /{prefix}/v{v:02d}/\n' for v,_ in vols)
open(os.path.join(base,'index.md'),'w').write(f"---\nlayout: page\ntitle: ཀོང་སྤྲུལ་རིན་པོ་ཆེའི་གསུང་འབུམ། རྒྱ་ཆེན་བཀའ་མཛོད།\n# 噶玛勒谢林 DharmaDownload 录入本（底本不丹帕罗版 BDRC W21808），第 1–14、16 函；第 15 函暂缺；只收藏文\nsearch: false\ncatalog:\n  style: shrine\n  items:\n{items}---\n\n<Catalog />\n")
for v,n in vols:
    d=os.path.join(base,f'v{v:02d}');os.makedirs(d,exist_ok=True)
    open(os.path.join(d,'index.md'),'w').write(f'---\nlayout: page\ntitle: {LETTERS[v-1]}\n# 第 {v} 函（{n} 篇）：清单存放在 R2，来自 texts/{prefix}/v{v:02d}/\nsearch: false\ncatalog:\n  style: list\n  texts: {prefix}/v{v:02d}\n---\n\n<Catalog />\n')
print(vols, sum(count.values()))
for x in nohead: print('NOHEAD',x)
