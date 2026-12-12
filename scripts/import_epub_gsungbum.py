#!/usr/bin/env python3
# ============================================================
# 把出版社排版的电子书文集（每函一个 .epub，Adobe InDesign 导出；heading1＝篇题，heading2/3＝章节）
# 转成 texts/<前缀>/vNN/NNN.md。缺函若只有 PDF（文字层可抽取），按“༄༅། །……བཞུགས་སོ”分篇。
# 首用于《རྗེ་ཡབ་སྲས་གསུམ་གྱི་གསུང་འབུམ་སྡུད་སྒྲིག་ཁང་》2022 年版宗喀巴文集（十九函，epub 十八函＋ང་པ PDF）。
#
# 用法：python3 scripts/import_epub_gsungbum.py <目录> <网址前缀> <文集藏文名> <说明>
#   目录里文件名须含函次“ཀ་པ། ཁ་པ། …”；例：
#   python3 scripts/import_epub_gsungbum.py /tmp/宗喀巴 gsung-bum/tsongkhapa 'རྗེ་ཙོང་ཁ་པའི་གསུང་འབུམ།' '2022 年《རྗེ་ཡབ་སྲས་གསུམ་གྱི་གསུང་འབུམ》排印本'
# ============================================================
import os, re, sys, glob, html, zipfile
from urllib.parse import unquote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_dt_collection as D

LET = 'ཀ ཁ ག ང ཅ ཆ ཇ ཉ ཏ ཐ ད ན པ ཕ བ མ ཙ ཚ ཛ ཝ ཞ ཟ འ ཡ ར ལ ཤ ས ཧ ཨ'.split()
TIB = re.compile(r'[ཀ-ྼ]')


def txt(s):
    s = html.unescape(re.sub(r'<[^>]+>', '', s)).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', s).strip()


def write(path, title, order, blocks):
    """blocks：[('h', 章节名) | ('p', 段落)]"""
    short = re.sub(r'^༄[༅༄]*[།༎\s]*', '', title)
    short = re.sub(r'\s*(ཞེས་བྱ་བ་?)?\s*བཞུགས(་སོ)?[།༎\s]*$', '', short).strip(' །') or title
    out = ['---', f'title: {D.fix_title(short)}', f'order: {order}', '---', '',
           f'<h1 class="rz-t-title">{D.esc(title)}</h1>', '']
    for k, t in blocks:
        if k == 'h': out += [f'<p class="rz-t-head">{D.esc(t)}</p>', '']
        else:
            for p in D.split_long(t):
                if p.strip(): out += [f'<p class="bo">{D.esc(p.strip())}</p>', '']
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', encoding='utf-8').write(D.space_shad('\n'.join(out)))


def epub_works(f):
    z = zipfile.ZipFile(f)
    opf = [n for n in z.namelist() if n.endswith('.opf')][0]
    o = z.read(opf).decode('utf-8'); d = os.path.dirname(opf)
    man = dict(re.findall(r'<item id="([^"]+)" href="([^"]+)"', o))
    works, cur = [], None
    for idref in re.findall(r'<itemref idref="([^"]+)"', o):
        x = z.read(os.path.join(d, unquote(man[idref]))).decode('utf-8')
        for cls, body in re.findall(r'<p[^>]*class="([^"]*)"[^>]*>(.*?)</p>', x, re.S):
            t = txt(body)
            if not TIB.search(t): continue
            c = cls.split()[0]
            if c in ('heading1', 'heading-1'):
                cur = [t, []]; works.append(cur)
            elif cur is None or c.startswith(('content', 'karchak', 'Karchak', 'front-page')): continue
            elif c.startswith('heading'): cur[1].append(('h', t))
            else: cur[1].append(('p', t))
    return works


def pdf_works(f, vol_name):
    from pypdf import PdfReader
    pages = []
    for pg in PdfReader(f).pages:
        lines = (pg.extract_text() or '').split('\n')
        if lines and re.match(r'^\S*(གསུང་འབུམ|བཞུགས)\S*\s*[0-9༠-༩IVX]*$', lines[0].strip()): lines = lines[1:]
        pages.append(lines)
    s = ''
    for lines in pages:
        for line in lines:
            line = line.strip()
            if not line or not TIB.search(line): continue
            s += line if (not s or s.endswith('་')) else ' ' + line
    s = re.sub(r'\s+་', '་', s); s = re.sub(r'\s+', ' ', s)
    heads = list(re.finditer(r'༄༅[།\s]+((?:(?!༄)[^།]|།(?!\s*།)){4,300}?བཞུགས་སོ[།༎\s]*)', s))
    works = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(s)
        body = s[m.end():end]
        parts = [p for p in re.split(r'(?=༈)', body) if p.strip()]
        works.append([m.group(0).strip(), [('p', p.strip()) for p in parts]])
    return works


def main(src, prefix, title, note):
    vols = []
    for v, L in enumerate(LET, 1):
        fs = [f for f in glob.glob(os.path.join(src, '*')) if f' {L}་པ།' in os.path.basename(f)]
        if fs: works = epub_works(fs[0])
        else:
            pdf = [f for f in glob.glob(os.path.join(src, '*.pdf'))
                   if any(f'{L}་པ།' in (t or '') for t in [__import__('pypdf').PdfReader(f).pages[min(3, len(__import__('pypdf').PdfReader(f).pages) - 1)].extract_text()])]
            if not pdf: continue
            works = pdf_works(pdf[0], L)
        if v > 1: works = [w for w in works if not w[0].startswith('དཔེ་སྐྲུན་གསལ་བཤད')]
        for n, (t, blocks) in enumerate(works, 1):
            write(os.path.join(D.ROOT, 'texts', prefix, f'v{v:02d}', f'{n:03d}.md'), t, n, blocks)
        vols.append((v, len(works)))
        print(L, len(works), flush=True)
    base = os.path.join(D.ROOT, prefix); os.makedirs(base, exist_ok=True)
    items = ''.join(f'    - title: {LET[v - 1]}\n      link: /{prefix}/v{v:02d}/\n' for v, _ in vols)
    open(os.path.join(base, 'index.md'), 'w', encoding='utf-8').write(
        f'---\nlayout: page\ntitle: {title}\n# {note}；scripts/import_epub_gsungbum.py 导入，只收藏文\n'
        f'search: false\ncatalog:\n  style: shrine\n  items:\n{items}---\n\n<Catalog />\n')
    for v, n in vols:
        d = os.path.join(base, f'v{v:02d}'); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.md'), 'w', encoding='utf-8').write(
            f'---\nlayout: page\ntitle: {LET[v - 1]}\n# 第 {v} 函（{n} 篇）：清单存放在 R2，来自 texts/{prefix}/v{v:02d}/\n'
            f'search: false\ncatalog:\n  style: list\n  texts: {prefix}/v{v:02d}\n---\n\n<Catalog />\n')
    print(prefix, sum(n for _, n in vols), '篇', len(vols), '函')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2].strip('/'), sys.argv[3], sys.argv[4])
