#!/usr/bin/env python3
# 抓取 ndllib.org 阅读器整部文集存成 raw/vNN.json，供 import_ndllib.py 使用。用法：python3 scripts/fetch_ndllib.py <起函> <止函>（代号 CMR 写在脚本里，按需改）
import re, html, json, os, time, subprocess, sys
B='https://ndllib.org/reader'
def get(url):
    for k in range(4):
        r=subprocess.run(['curl','-s','-m','60','-f',url],capture_output=True)
        if r.returncode==0: return r.stdout.decode('utf-8')
        time.sleep(3)
    raise SystemExit('fail '+url)
os.makedirs('raw',exist_ok=True)
for v in range(int(sys.argv[1]),int(sys.argv[2])+1):
    out=f'raw/v{v:02d}.json'
    if os.path.exists(out): continue
    idx=get(f'{B}/CMR{v:03d}/CMR{v:03d}.html')
    links=re.findall(r'href="(CMR\d+-T\d+\.html)".*?<div class="text-bo">(.*?)</div>',idx,re.S)
    texts=[]
    for href,title in links:
        s=get(f'{B}/CMR{v:03d}/{href}')
        ps=[html.unescape(re.sub(r'<[^>]+>',' ',p)) for p in re.findall(r'<p class="tei-p"[^>]*>(.*?)</p>',s,re.S)]
        texts.append({'id':href[:-5],'title':html.unescape(title).strip(),'paras':ps})
        time.sleep(0.3)
    json.dump({'vol':v,'title':html.unescape(re.search(r'<h1>(.*?)</h1>',idx).group(1)),'texts':texts},open(out,'w'),ensure_ascii=False)
    print(v,len(texts),sum(len(''.join(t['paras'])) for t in texts),flush=True)
