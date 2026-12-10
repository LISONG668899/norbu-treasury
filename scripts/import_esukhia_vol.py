#!/usr/bin/env python3
"""
把 Esukhia 德格版全文的一函（text/NNN_*.txt）转成 texts/ 下的一篇经文 .md（逐叶标页码）。
用于藏汉佛教精华数据里缺的函，如丹珠尔第 213 函（目录）。
用法：python3 scripts/import_esukhia_vol.py <函文件.txt> <输出.md> <清单里的篇名> [函字母]
（篇首大标题自动取第一叶的“༄༅། །……བཞུགས་སོ”）
Esukhia 标记：[12a] 叶面，[12a.3] 行；( ) 夹注小字；{甲,乙} 改正（取乙）；[ ] 可疑处；# 校注插入点。
来源：https://github.com/Esukhia/derge-tengyur （Esukhia 校对，Barom Theksum Choling 资助）
"""
import html, re, sys

src, out, title = sys.argv[1], sys.argv[2], sys.argv[3]
letter = sys.argv[4] if len(sys.argv) > 4 else ''

pages, cur = [], None
for line in open(src, encoding='utf-8-sig'):
    m = re.match(r'\[(\d+[ab])\]', line)
    if m:
        cur = [m.group(1), []]; pages.append(cur); continue
    m = re.match(r'\[\d+[ab]\.\d+\](.*)', line)
    if m and cur:
        cur[1].append(m.group(1).rstrip('\n'))


def clean(t):
    t = re.sub(r'\{[^{},]*,([^{}]*)\}', r'\1', t)        # {误,正} 取正
    t = t.replace('#', '')
    t = re.sub(r'[\[\]]', '', t)                          # [ ] 只是标出可疑处，文字保留
    t = html.escape(t, quote=False)
    t = re.sub(r'\(\*?([^()]*)\)', r'<span class="yig-chung">\1</span>', t)   # 夹注
    return t


body = []
for folio, lines in pages:
    text = ''.join(lines).strip()
    if not text:
        continue
    lab = f'{letter} {folio}'.strip()
    body.append(f'<div class="rz-folio">{lab}</div>')
    body.append(f'<p class="bo">{clean(text)}</p>')

head = re.search(r'༄༅། །(.*?བཞུགས་སོ)', ''.join(pages[0][1])) if pages else None
h1 = head.group(1) + '།' if head else title
md = ['---', f'title: {title}', 'order: 1', '---', '',
      f'<h1 class="rz-t-title">{html.escape(h1, quote=False)}</h1>', ''] + body + ['',
      '<p class="rz-src">ཡིག་ཆ་འདི་ Esukhia ནས་ཞུ་དག་བྱས་པའི་སྡེ་དགེའི་བསྟན་འགྱུར་ལས་བླངས། · Text from the Esukhia Derge Tengyur (github.com/Esukhia/derge-tengyur)</p>', '']
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from import_pktc import space_shad   # 垂符后补空格（藏文断句）
open(out, 'w', encoding='utf-8').write(space_shad('\n'.join(md)))
print(len(pages), 'pages')
