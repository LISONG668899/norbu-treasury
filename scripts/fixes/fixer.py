import sys,os,re,glob,json,collections
sys.path.insert(0,'/home/claude/fixes'); 
V=json.load(open('/home/claude/ocr/vocab.json'))
ROOT='/home/claude/norbu-treasury'
ANU_COLS={'dpe-tshogs/druk-chos-mdzod','dpe-tshogs/gdams-ngag-mdzod','druk-gsung-bum/ba-ra-ba','druk-gsung-bum/gling-ras-pa','druk-gsung-bum/gtsang-pa-rgya-ras','druk-gsung-bum/lo-ras-pa','druk-gsung-bum/phag-mo-gru-pa','druk-gsung-bum/seng-ge-mtshan-dgu','chos-byung/ta-si-bka-chems'}
OCR_COLS={'gsung-bum/chodrak-gyatso','gsung-bum/mikyo-dorje-sungbum','gsung-bum/shakya-chokden'}
COMMON={'མི','ན','དེ','ནི','ཡི','གི','ཀྱི','གྱི','ཏེ','སྟེ','དུ','ཏུ','སུ','རུ','ལ','ཞེ','པོ','བོ','མོ','པ','བ','མ','བུ','ཆ','སྔ','རེ','ཀུ','ལོ','ཏོ','དོ','ཡ','ཀ','ཅི','ཇི','སོ','འོ','ནོ','ཏོ'}
SKT=re.compile(r'[ཱཿྃཾྀྂ]|ཧཱུ|ཕཊ|སྭཱ|ཨོཾ|བཛྲ|པདྨ|ཛཿ|ཧོཿ|ཧྲཱིཿ')
MK=re.compile(r'([ཀ-ྼ]+)([༵༷])(?=[་།༔\s<]|$)')
def bare(s): return re.fullmatch(r'[ཀ-ཬ][ཱ-྄ྐ-ྼ]*',s) is not None
st=collections.Counter()
def fix_marks(t,col):
    t2=re.sub(r'(?<=[་\s།>])[༵༷]+','',t); st['stray_mark']+=len(t)-len(t2); t=t2
    anu=col in ANU_COLS
    def rep(m):
        syl=m.group(1); ctx=t[max(0,m.start()-20):m.end()+20]
        ok = anu and bare(syl)
        if not ok: return m.group(0)
        st['anusvara']+=1
        return syl+('ྃ' if syl.startswith('ཧ') and syl.endswith('ུ') else 'ཾ')
    if anu:
        n=len(re.findall('[\u0f35\u0f37]',t))
        t=t.replace('ཧ\u0f37ཱུ','ཧཱུ\u0f83').replace('ཧ\u0f35ཱུ','ཧཱུ\u0f83')
        t=re.sub(r'(ཧཱ?ུ)[\u0f35\u0f37]',lambda m:m.group(1)+'\u0f83',t)
        t=re.sub(r'(?<=[\u0f40-\u0fbc\u0f85])[\u0f35\u0f37]','\u0f7e',t)
        st['anusvara']+=n-len(re.findall('[\u0f35\u0f37]',t))
        return t
    return MK.sub(rep,t)
def fix_foreign(t):
    n=len(t)
    t=re.sub(r'[ᨀ-᪯](?=[།\s]*།)','༄༅',t)
    t=re.sub(r'[-ᨀ-᪯]','',t)
    st['foreign']+=n-len(t); return t
BOILER=[r'༄༅[།\s]*བོད་ཀྱི་ནང་བསྟན་དཔེ་ཚོགས་ལྟེ་གནས[།\s]*',r'དཔལ་བརྩེགས་བོད་ཡིག་དཔེ་རྙིང་ཞིབ་འཇུག་ཁང་གིས་བསྒྲིགས[།\s]*']
def valid(tok): return V.get(tok,0)>=20
def junkstart(p):
    """drop garbled leading segment of a paragraph (OCR ornamental first line)"""
    toks=[(m.start(),m.group()) for m in re.finditer(r'[ཀ-ྼ]+',p)]
    for i in range(len(toks)):
        win=toks[i:i+5]
        if len(win)==5 and all(valid(x) for _,x in win):
            cut=toks[i][0]
            # back up to include a preceding ༄༅/shad start only
            if cut>0 and cut<500 and sum(1 for _,x in toks[:i] if not valid(x))>=2:
                st['junk_start']+=1; return p[cut:]
            return p
    return p
JT=re.compile(r'(?:(?<=[\s་།])|^)((?:[ཱ-྇ྐ-ྼ][ཀ-ྼ]*|[ཀ-ྼ]{1,2})[་\s།]*){4,}')
def junkruns(p):
    # remove runs of >=4 tokens that are invalid & short garbage (orphan vowel signs etc)
    def rep(m):
        seg=m.group(0); toks=re.findall(r'[ཀ-ྼ]+',seg)
        bad=[x for x in toks if not valid(x)]
        if len(toks)>=4 and len(bad)>=0.75*len(toks) and not SKT.search(seg) and any(re.match(r'[ཱ-྇ྐ-ྼ]',x) for x in toks):
            st['junk_run']+=1; return ' '
        return seg
    return JT.sub(rep,p)
def process(f,col):
    s=open(f,encoding='utf-8').read(); o=s
    head,sep,body=s.partition('\n---\n') if s.startswith('---') else ('',None,s)
    if sep is None: head,body='',s
    body=fix_foreign(body); body=fix_marks(body,col)
    for b in BOILER:
        n=len(body); body=re.sub(b,'',body); st['boiler']+= (n!=len(body))
    if col in OCR_COLS:
        ps=re.findall(r'<p class="bo">(.*?)</p>',body,re.S)
        if ps:
            first=junkstart(ps[0])
            if first!=ps[0]: body=body.replace('<p class="bo">'+ps[0]+'</p>','<p class="bo">'+first+'</p>',1)
        body=re.sub(r'(<p class="bo">)(.*?)(</p>)',lambda m:m.group(1)+junkruns(m.group(2))+m.group(3),body,flags=re.S)
    body=re.sub(r'<p class="bo">\s*</p>\n*','',body)
    new=(head+sep+body) if sep else body
    # title cleanup: foreign chars
    new=re.sub(r'^(title: .*)$',lambda m:re.sub(r'[-ᨀ-᪯]','',m.group(1)),new,count=1,flags=re.M)
    if new!=o: open(f,'w',encoding='utf-8').write(new); return True
    return False
if __name__=='__main__':
    changed=collections.Counter()
    for f in glob.glob(f'{ROOT}/texts/**/*.md',recursive=True):
        rel=f[len(ROOT)+7:]; col='/'.join(rel.split('/')[:2])
        if col=='gsung-bum/mipham': continue
        if process(f,col): changed[col]+=1
    print(dict(st)); print(dict(changed))
