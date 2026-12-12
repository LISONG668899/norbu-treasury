import re,subprocess,sys,json
def get(rid):
    return subprocess.run(['curl','-sS','-m','40',f'https://purl.bdrc.io/resource/{rid}.ttl'],capture_output=True,text=True).stdout
def info(rid):
    s=get(rid)
    lab=(re.search(r'skos:prefLabel\s+"([^"]+)"',s) or [None,''])[1]
    idx=(re.search(r'partTreeIndex\s+"([^"]+)"',s) or [None,''])[1]
    parts=re.findall(r'bdr:(MW3PD1288_[0-9A-F]+)',s.split('hasPart',1)[1].split(';')[0]) if 'hasPart' in s else []
    v=re.search(r'contentLocationVolume\s+(\d+)',s); p=re.search(r'contentLocationPage\s+(\d+)',s); e=re.search(r'contentLocationEndPage\s+(\d+)',s); ev=re.search(r'contentLocationEndVolume\s+(\d+)',s)
    return dict(id=rid,label=lab,idx=idx,parts=parts,vol=int(v[1]) if v else None,page=int(p[1]) if p else None,end=int(e[1]) if e else None,evol=int(ev[1]) if ev else None)
out=[]
def walk(rid,depth):
    i=info(rid); i['depth']=depth; out.append(i)
    print('  '*depth+f"{i['idx']} v{i['vol']}-{i['evol']} p{i['page']}-{i['end']} {i['label'][:90]}",flush=True)
    if depth<int(sys.argv[2]):
        for c in i['parts']: walk(c,depth+1)
walk(sys.argv[1],0)
json.dump(out,open(sys.argv[3],'w'),ensure_ascii=False)
