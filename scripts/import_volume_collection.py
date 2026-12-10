# ============================================================
# 把“按函整理、未分篇”的藏文丛书（藏汉佛教精华网站 canon 格式：catalog.json + 每函若干段 JSON）
# 转成 texts/ 里一篇篇的 .md：每函按篇首“༄༅། །……བཞུགས་སོ”自动分篇。
# 用于《གདམས་ངག་མཛོད།》等 OpenPecha OCR 本（文字未校勘，分篇以能认出的篇题为准）。
#
# 用法：python3 scripts/import_volume_collection.py <canon 目录> <网址前缀> <函字母,逗号分隔>
#   例：python3 scripts/import_volume_collection.py /tmp/dnd/dam-ngag-dzod dpe-tshogs/gdams-ngag-mdzod \
#        ka,kha,ga,nga,ca,cha,ja,nya,ta,tha,da,na,pa,pha,ba,ma,tsa,tsha
# 生成：texts/<前缀>/<函>/00.md（函首：书名页与目录）、01.md、02.md ……
# ============================================================
import html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_pktc import space_shad   # 垂符后补空格（藏文断句）

TITLE = re.compile(r'༄[༅༄]*[།༎ \u00a0]+((?:(?!༄)[^།\n]|།(?!\s*།)){4,240}?བཞུགས་སོ)[།༎ \u00a0]*')

def short(t):
    t = re.sub(r'^[^\u0F40-\u0F6C]+', '', t)          # 去掉篇题前残留的符号（如 ྋ །）
    t = re.sub(r'\s*(?:[ཞཅཤ]ེས་བྱ་བ(?:་|\s)?)?བཞུགས་སོ[།༎\s]*$', '', t).strip()
    t = re.sub(r'[།༎\s]+$', '', t)
    t = re.sub(r'(?<!ང)་$', '', t)
    return t if re.search(r'[ཀགཤ][ཱ-྄]*$', t) else t + '།'

def main(src, prefix, letters):
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'texts', prefix)
    catalog = json.load(open(os.path.join(src, 'catalog.json'), encoding='utf-8'))
    catalog.sort(key=lambda e: e['volume'])
    assert len(catalog) == len(letters), (len(catalog), len(letters))
    esc = lambda s: html.escape(s, quote=False)
    for e, vol in zip(catalog, letters):
        paras = []
        for k in range(1, len(e['parts']) + 1):
            paras += json.load(open(os.path.join(src, e['t'], f'{k}.json'), encoding='utf-8'))['paras']
        # 全函连成一串，记下每段起点，找篇题
        text, starts = '', []
        for label, t in paras:
            starts.append(len(text)); text += t + '\n'
        # 篇题里最多两个 “།”（再多就是正文句子，不是篇题）
        cuts = [(m.start(), m.group(0).strip(), m.group(1)) for m in TITLE.finditer(text) if m.group(1).count('།') <= 2]
        works = [(0, '', 'དཀར་ཆག')] + cuts if not cuts or cuts[0][0] > 0 else cuts
        os.makedirs(os.path.join(root, vol), exist_ok=True)
        for n, (a, head, title) in enumerate(works):
            b = works[n + 1][0] if n + 1 < len(works) else len(text)
            out = ['---', f'title: {short(title)}', f'order: {n}', '---', '']
            body_from = a + len(head) if head else a
            if head: out += [f'<h1 class="rz-t-title">{esc(head)}</h1>', '']
            for i, (label, t) in enumerate(paras):
                s = starts[i]; e2 = s + len(t)
                lo, hi = max(s, body_from), min(e2, b)
                if lo >= hi: continue
                seg = text[lo:hi].strip()
                if not seg: continue
                out += [f'<div class="rz-folio">{esc(label)}</div>', f'<p class="bo">{esc(seg)}</p>', '']
            open(os.path.join(root, vol, f'{n:02d}.md'), 'w', encoding='utf-8').write(space_shad('\n'.join(out)))
        print(f'{vol}: {len(works)} 篇')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2].strip('/'), sys.argv[3].split(','))
