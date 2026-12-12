import re,sys,os
from rapidfuzz import fuzz
from rapidfuzz.distance import Levenshtein as L
def norm(s):
    s=re.sub(r'<[^>]+>','',s); s=re.sub(r'[^ༀ-࿿]','',s)
    return re.sub(r'[༄༅།༎༑༔]','',s)
T=norm(' '.join(re.findall(r'<p class="bo">(.*?)</p>',open(sys.argv[1]).read(),re.S)))
dirs=sys.argv[2:]; tot={d:[0,0] for d in dirs}
# reference window for a page = union of what every engine aligns to
for p in sorted(os.listdir(dirs[0])):
    outs={d:norm(open(os.path.join(d,p)).read()) for d in dirs}
    spans=[fuzz.partial_ratio_alignment(o,T) for o in outs.values() if len(o)>50]
    s=min(a.dest_start for a in spans); e=max(a.dest_end for a in spans)
    ref=T[s:e]
    row=[p]
    for d,o in outs.items():
        ed=L.distance(o,ref); tot[d][0]+=ed; tot[d][1]+=len(ref); row.append(f"{100*ed/len(ref):.1f}%")
    print(*row)
print('TOTAL',*[f"{d.split('/')[-1]}:{100*a/b:.2f}%" for d,(a,b) in tot.items()])
