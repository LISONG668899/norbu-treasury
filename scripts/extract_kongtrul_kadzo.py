import os,re,sys,json,docx
X='/home/claude/kgz/x'; R='/home/claude/kgz/rtftxt'
out=[]
for root,_,fs in os.walk(X):
    for f in fs:
        m=re.match(r'(\d+)_(\d+)_',f)
        if not m: print('skip',f);continue
        p=os.path.join(root,f)
        if f.endswith('.docx'):
            paras=[pp.text for pp in docx.Document(p).paragraphs]
        else:
            paras=open(os.path.join(R,f[:-4]+'.txt'),encoding='utf-8-sig',errors='replace').read().split('\n')
        paras=[x.strip() for x in paras if x.strip()]
        out.append({'v':int(m[1]),'n':int(m[2]),'f':f,'paras':paras})
out.sort(key=lambda e:(e['v'],e['n']))
json.dump(out,open('/home/claude/kgz/all.json','w'),ensure_ascii=False)
for e in out[:3]+out[100:102]: print(e['v'],e['n'],e['f'],len(e['paras']),e['paras'][:3])
