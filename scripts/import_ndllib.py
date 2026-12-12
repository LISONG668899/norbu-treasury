#!/usr/bin/env python3
# ============================================================
# 把 ndllib.org 阅读器上的整部文集（TEI 录入本，每函一页清单 CMRxxx.html，每篇一页 CMRxxx-Tnnnn.html）
# 抓下的 JSON（scripts 外先用抓取脚本存成 raw/vNN.json：{vol,title,texts:[{id,title,paras}]}）转成 texts/ 里的 .md。
# 一篇一个 .md，逐页段落连成一串再按长度在“ོ། །”处分段；函次用藏文字母（第 31 函起加 ི）。
#
# 用法：python3 scripts/import_ndllib.py <raw 目录> <网址前缀> <文集藏文名> <说明>
#   例：python3 scripts/import_ndllib.py /tmp/cmr/raw gsung-bum/karma-chagme 'ཀརྨ་ཆགས་མེད་ཀྱི་གསུང་འབུམ།' 'ndllib.org CMR001–CMR060'
# ============================================================
import os, re, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_dt_collection import write_text, fix_title, ROOT

BASE = 'ཀ ཁ ག ང ཅ ཆ ཇ ཉ ཏ ཐ ད ན པ ཕ བ མ ཙ ཚ ཛ ཝ ཞ ཟ འ ཡ ར ལ ཤ ས ཧ ཨ'.split()
LET = BASE + [b + 'ི' for b in BASE] + [b + 'ུ' for b in BASE]


def main(raw, prefix, title, note):
    vols = []
    for f in sorted(glob.glob(os.path.join(raw, 'v*.json'))):
        d = json.load(open(f, encoding='utf-8')); v = d['vol']
        n = 0
        for t in d['texts']:
            body = ' '.join(p.strip() for p in t['paras'] if p.strip())
            body = re.sub(r'\s+', ' ', body)
            if not body: continue
            n += 1
            title = t['title'].strip()
            if len(title) > 300: title = title[:title.index('།') + 1] if '།' in title else title[:200]   # 个别篇名误收了正文
            write_text(os.path.join(ROOT, 'texts', prefix, f'v{v:02d}', f'{n:03d}.md'), fix_title(title), n, body)
        vols.append((v, n))
    base = os.path.join(ROOT, prefix); os.makedirs(base, exist_ok=True)
    items = ''.join(f'    - title: {LET[v - 1]}\n      link: /{prefix}/v{v:02d}/\n' for v, _ in vols)
    open(os.path.join(base, 'index.md'), 'w', encoding='utf-8').write(
        f'---\nlayout: page\ntitle: {title}\n# {note}；scripts/import_ndllib.py 导入，只收藏文\n'
        f'search: false\ncatalog:\n  style: shrine\n  items:\n{items}---\n\n<Catalog />\n')
    for v, n in vols:
        d = os.path.join(base, f'v{v:02d}'); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.md'), 'w', encoding='utf-8').write(
            f'---\nlayout: page\ntitle: {LET[v - 1]}\n# 第 {v} 函（{n} 篇）：清单存放在 R2，来自 texts/{prefix}/v{v:02d}/\n'
            f'search: false\ncatalog:\n  style: list\n  texts: {prefix}/v{v:02d}\n---\n\n<Catalog />\n')
    print(prefix, sum(n for _, n in vols), '篇', len(vols), '函')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2].strip('/'), sys.argv[3], sys.argv[4])
