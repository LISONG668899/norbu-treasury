import os,re,glob,json,subprocess
R='/home/claude/norbu-treasury'
def rd(f): return open(f,encoding='utf-8').read()
def body_txt(s): return re.sub(r'\s+',' ',re.sub(r'<[^>]+>','',s.split('\n---\n',1)[-1])).strip()
def tib(s): return len(re.findall('[ༀ-࿿]',s))
removed=[];retitled=[];merged=[]
def gitrm(f):
    r=subprocess.run(['git','-C',R,'rm','-q','-f',f[len(R)+1:]],capture_output=True)
    if r.returncode and os.path.exists(f): os.remove(f)
    removed.append(f[len(R)+1:])
# 1. shakya-chokden first-of-volume "དཀར་ཆག"
for f in sorted(glob.glob(f'{R}/texts/gsung-bum/shakya-chokden/v*/001.md')):
    s=rd(f)
    if not re.search(r'^title: དཀར་ཆག',s,re.M): continue
    ps=re.findall(r'<p class="bo">(.*?)</p>',s,re.S); txt=' '.join(ps)
    k=txt.find('དཀར་ཆག་བཞུགས')
    start=None
    if k>=0:
        for m in re.finditer(r'༄༅[།\s]+([^༄]{8,300}?)(?:ཞེས་བྱ་བ་?)?\s*བཞུགས(?:སོ)?[།\s]*',txt[k+10:]):
            p=k+10+m.start()
            if tib(txt[p:])>3000: start=(p,m.group(1).strip(' །')); break
    if start is None:
        if tib(txt)<5000: gitrm(f)
        continue
    p,title=start; newbody=txt[p:]
    title=re.sub(r'\s+',' ',title).strip(' །་')+'།'
    head=f'---\ntitle: {title}\norder: 1\n---\n\n<h1 class="rz-t-title">{title}</h1>\n\n'
    # re-split paragraphs roughly at shad boundaries ~ keep as one block per ~3000 chars
    parts=[];cur=''
    for seg in re.split(r'(?<=། །)',newbody):
        cur+=seg
        if len(cur)>2500: parts.append(cur); cur=''
    if cur: parts.append(cur)
    open(f,'w',encoding='utf-8').write(head+''.join(f'<p class="bo">{x.strip()}</p>\n\n' for x in parts)); retitled.append((f[len(R)+1:],title[:60]))
# 2. volume-label / empty catalog texts in today's collections
for col in ['gorampa','tsongkhapa','karma-chagme','sera-jetsun','kongtrul-kadzo','chodrak-gyatso','mikyo-dorje-sungbum','mikyo-dorje']:
    for f in sorted(glob.glob(f'{R}/texts/gsung-bum/{col}/v*/*.md')):
        s=rd(f); t=re.search(r'^title: (.*)$',s,re.M).group(1); b=body_txt(s); n=tib(b)
        label = n<700 and re.search(r'གསུང་འབུམ་(?:པོད|གླེགས)|གསུང་འབུམ[^།]{0,20}པ[་།]?$|དཔེ་ཚོགས་ལྟེ་གནས',t)
        catalog_empty = t.startswith('དཀར་ཆག') and n<200
        title_only = n<200 and n<=tib(t)+60 and not re.search(r'དཔེའུ་རིས|དཔེ་རིས|རི་མོ',t)
        if label or catalog_empty or title_only:
            if title_only and not (label or catalog_empty):
                # merge: append nothing (body = title) -> drop
                pass
            gitrm(f)
# 3. tiny OCR fragments (< 120 Tibetan chars) in OCR collections: append to previous text
for col in ['chodrak-gyatso','mikyo-dorje-sungbum']:
    for d in sorted(glob.glob(f'{R}/texts/gsung-bum/{col}/v*')):
        fs=sorted(glob.glob(d+'/*.md'))
        for i,f in enumerate(fs):
            if not os.path.exists(f) or i==0: continue
            s=rd(f); b=body_txt(s)
            if tib(b)<120:
                prev=fs[i-1]
                if not os.path.exists(prev): continue
                ps=re.findall(r'<p class="bo">(.*?)</p>',s,re.S)
                pv=rd(prev).rstrip()+'\n\n'+''.join(f'<p class="bo">{x}</p>\n\n' for x in ps)
                open(prev,'w',encoding='utf-8').write(pv); gitrm(f); merged.append(f[len(R)+1:])
print('removed',len(removed)); print('\n'.join(removed))
print('retitled',retitled); print('merged',merged)
