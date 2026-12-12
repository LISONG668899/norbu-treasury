#!/usr/bin/env python3
# ============================================================
# 把 OpenPecha 的 OPF 文集（BDRC 扫描本的 Google OCR：<id>.opf/base/*.txt + layers/*/Pagination.yml）
# 转成 texts/ 里一篇篇的 .md，只收藏文。
# 每函：去掉 BDRC 书名页等非藏文页、去掉逐页书眉，全函连成一串，按篇首“༄༅། །……བཞུགས་སོ”分篇；
# 第一个篇题之前的内容（函首目录等）若够长，作为“དཀར་ཆག”单独一篇，否则不收（函名签不作经文）。
# 文字为 OCR 原样，未校勘。
#
# 用法：python3 scripts/import_opf_collection.py <xxx.opf 目录> <网址前缀> <文集藏文名>
#   OCR 很差、篇题常认不出“བཞུགས་སོ”的（如拉卜楞版宗喀巴全集），末尾加 loose：短页里近末尾有“བཞུགས”就当书名页
#   例：python3 scripts/import_opf_collection.py /tmp/I56BF8105.opf gsung-bum/tsongkhapa 'རྗེ་ཙོང་ཁ་པའི་གསུང་འབུམ།'
# 生成：texts/<前缀>/vNN/NNN.md、<前缀>/index.md（经龛）、<前缀>/vNN/index.md
# ============================================================
import os, re, sys
import yaml
from difflib import SequenceMatcher
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_dt_collection import write_text, write_pages, fix_title, ROOT

TIB = re.compile(r'[ཀ-ྼ]')
HEAD = re.compile(r'༄[༅༄]*[།༎ ]+((?:(?!༄)[^།\n]|།(?!\s*།)){4,240}?)(?:ཞེས་བྱ་བ་?)?བཞུགས་སོ[།༎ ]*')


def volumes(opf):
    meta = yaml.safe_load(open(os.path.join(opf, 'meta.yml'), encoding='utf-8'))
    bases = meta.get('bases') or (meta.get('source_metadata') or {}).get('base') or {}
    vols = []
    for vid, b in bases.items():
        vols.append((int(b.get('order') or b.get('source_metadata', {}).get('volume_number')), str(vid), b.get('base_file') or f'{vid}.txt'))
    return sorted(vols)


def pages(opf, vid, base_file):
    text = open(os.path.join(opf, 'base', base_file), encoding='utf-8').read()
    lay = os.path.join(opf, 'layers', vid, 'Pagination.yml')
    if os.path.exists(lay):
        ann = yaml.safe_load(open(lay, encoding='utf-8'))['annotations'].values()
        spans = sorted((a['span']['start'], a['span']['end']) for a in ann)
        return [text[s:e + 1] for s, e in spans]
    return re.split(r'\n{4,}', text)


def join_lines(t):
    out = ''
    for line in t.split('\n'):
        line = line.strip()
        if not line or len(TIB.findall(line)) < max(2, len(line) * 0.5): continue   # 拉丁文、页码等杂行
        out += line if (not out or out.endswith(('་', '༌'))) else ' ' + line
    return re.sub(r'\s+', ' ', out).strip()


def strip_headers(pgs):
    """逐页开头若是本函反复出现（≥3 页）的短句，就是书眉，去掉"""
    first = lambda t: (re.match(r'^([^།]{1,40}།)\s*', t) or [None])[0]
    freq = {}
    for t in pgs:
        f = first(t)
        if f and not f.startswith('༄'): freq[f.strip()] = freq.get(f.strip(), 0) + 1
    return [t[len(first(t)):] if first(t) and freq.get(first(t).strip(), 0) >= 3 else t for t in pgs]


PART = 150000   # 超过这个字数的一篇，分成几页（篇名后加 ༼༡༽ ༼༢༽ …），免得手机打开太慢
NUMS = '༠༡༢༣༤༥༦༧༨༩'


def main(opf, prefix, title, loose=False):
    vols = []
    for order, vid, bf in volumes(opf):
        pgs = [join_lines(p) for p in pages(opf, vid, bf)]
        pgs = strip_headers([p for p in pgs if p])
        text, starts, cands = '', [], []
        for p in pgs:
            starts.append(len(text))
            # 书名页：一页只有篇题（含“བཞུགས”、字数很少）
            tp = (len(p) < 500 and 'བཞུགས' in p[-40:]) if loose else \
                 (len(p) < 320 and re.search(r'བཞུགས་སོ[།༎ \s|]*$', p) and ('༄' in p or 'ཞེས་བྱ' in p))
            if tp:
                t = re.sub(r'^[^༄\u0F40-\u0F6C]*', '', p)
                t = re.sub(r'^.*༄[༅༄]*[།༎ ]*', '', t)
                if 'བཞུགས' not in t: continue
                t = t[:t.rindex('བཞུགས')]
                if len(TIB.findall(t)) >= 4: cands.append((len(text), t))
            text += p + ' '
        for m in HEAD.finditer(text):
            if m.group(1).count('།') <= 2: cands.append((m.start(), m.group(1)))
        cands.sort()
        heads = []
        for pos, t in cands:
            if heads and pos - heads[-1][0] < 1500 and SequenceMatcher(None, heads[-1][1][:60], t[:60]).ratio() > 0.5:
                continue     # 书名页与篇首重复的篇题，只算一次
            heads.append((pos, t))
        works = []
        first = heads[0][0] if heads else len(text)
        pre = text[:first].strip()
        if len(pre) > 300: works.append(('དཀར་ཆག', pre))
        for i, (pos, t) in enumerate(heads):
            end = heads[i + 1][0] if i + 1 < len(heads) else len(text)
            body = text[pos:end].strip()
            if len(body) < 80: continue
            t = re.sub(r'^.*༄[༅༄]*[།༎ ]*', '', t)
            t = fix_title(re.sub(r'\s*(?:[ཞཅཤ]ེས་བྱ་བ་?)?བཞུགས(?:་སོ)?[།༎\s]*$', '', re.sub(r'^[^\u0F40-\u0F6C]+', '', t)))
            if len(body) <= PART * 1.3:
                works.append((t, body)); continue
            k, parts = 0, []
            while k < len(body):
                cut = min(len(body), k + PART)
                if cut < len(body):
                    m = re.search(r'[ོ]། ?།', body[cut:cut + 20000])
                    cut = cut + m.end() if m else cut
                parts.append(body[k:cut]); k = cut
            for j, b in enumerate(parts, 1):
                works.append((f'{t} ༼{"".join(NUMS[int(c)] for c in str(j))}༽', b))
        for n, (t, body) in enumerate(works, 1):
            write_text(os.path.join(ROOT, 'texts', prefix, f'v{order:02d}', f'{n:03d}.md'), t, n, body)
        vols.append((order, len(works)))
        print(f'v{order:02d}', len(works), '篇', len(text), '字')
    write_pages(prefix, title, vols)
    for d, _, fs in os.walk(os.path.join(ROOT, prefix)):
        for f in fs:
            p = os.path.join(d, f); s = open(p, encoding='utf-8').read()
            s = s.replace('取自佛陀法藏整理的藏文本（scripts/import_dt_collection.py 导入），只收藏文',
                          f'取自 OpenPecha {os.path.basename(opf.rstrip("/"))}（BDRC 扫描本 OCR，未校勘；scripts/import_opf_collection.py 导入），只收藏文')
            open(p, 'w', encoding='utf-8').write(s)


if __name__ == '__main__':
    main(sys.argv[1].rstrip('/'), sys.argv[2].strip('/'), sys.argv[3], len(sys.argv) > 4 and sys.argv[4] == 'loose')
