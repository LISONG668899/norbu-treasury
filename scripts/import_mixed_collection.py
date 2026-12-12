# ============================================================
# 一部文集，各函文件格式混杂（.dct / .docx / .doc / .rtf / .pages）→ texts/<前缀>/<函>/NN.md，并生成各函目录页
# ------------------------------------------------------------
# 用法：python3 scripts/import_mixed_collection.py <计划.json>
# 计划（由人工核对压缩包后写出，已排好序、已去掉目录签和重复本）：
#   {"prefix": "druk-gsung-bum/lo-ras-pa",
#    "vols": [{"slug": "ka", "label": "ཀ",
#              "files": [{"path": "/tmp/x/f0001.dct", "name": "2 KA ཐུབ་ལྔའི་…"}, …]}, …]}
#   name 是原文件名去掉序号后的篇名，找不到篇题时用它
# .dct 用 import_dct_collection.py 的办法（篇题、截断篇题、偈颂误作篇题等的修正）；
# 其余格式先用 LibreOffice 转成 .docx，再用 import_gsung_bum.py 的 parse()
# 生成：texts/<前缀>/<函>/NN.md；<前缀>/<函>/index.md
# ============================================================
import json, os, re, shutil, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_pktc as P
import import_dct_collection as D
from import_gsung_bum import parse, to_md
from import_texts import docx_text, pages_text

HERE = os.path.dirname(os.path.abspath(__file__))

def to_docx(p, tmp):
    out = os.path.join(tmp, os.path.basename(p).rsplit('.', 1)[0] + '.docx')
    if not os.path.exists(out):
        subprocess.run(['soffice', '--headless', '--convert-to', 'docx', '--outdir', tmp, p],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return out

FOLIO = re.compile(r'༼\s*([༠-༩]+)\s*([ནབ])\s*(?:[༠-༩]+\s*)?༽')
def folios(md):
    """“༼༡༢ ན ༽”“༼༡༢ བ ༡༥༽”之类的原书叶码 → 页码小标；单独成段的并入下一段，篇首（篇题之前）的去掉"""
    if not FOLIO.search(md): return md
    fm, sep, body = md.partition('---\n\n')
    paras = re.split(r'\n\n', body.strip())
    out, carry, seen = [], '', False
    for p in paras:
        m = re.fullmatch(r'<p class="bo">\s*((?:' + FOLIO.pattern + r'\s*)+)</p>', p)
        if m:
            if seen: carry += m.group(1)
            continue
        if carry and p.startswith('<p class="bo">'):
            p = '<p class="bo">' + carry.strip() + ' ' + p[len('<p class="bo">'):]
            carry = ''
        seen = True
        out.append(p)
    body = '\n\n'.join(out) + '\n\n'
    body = FOLIO.sub(lambda m: f'<span class="rz-pg">{m.group(1)}{m.group(2)}</span>', body)
    return fm + sep + body

def short_head(md):
    """第一段只是“༄༅།།篇名།”（短、无标签）：当作篇题"""
    fm, sep, body = md.partition('---\n\n')
    m = re.match(r'<p class="bo">(༄[^<]{2,120})</p>\n\n', body)
    if not m or len(re.findall(r'།\s*།?', re.sub(r'^[༄༅།༎\s]+', '', m.group(1)))) > 1: return md
    head = m.group(1).strip()
    t = re.sub(r'[།༎\s]+$', '', re.sub(r'^[༄༅།༎\s]+', '', head)) + '།'
    fm = re.sub(r'^title: .*$', 'title: ' + t, fm, count=1, flags=re.M)
    return fm + sep + f'<h1 class="rz-t-title">{head}</h1>\n\n' + body[m.end():]

def convert(path, name, order, tmp):
    ext = path.rsplit('.', 1)[-1].lower()
    if ext == 'dct':
        D._names[path] = name
        title, md = P.convert(path, order)
        md = folios(md)
        if '<h1' not in md:
            md = short_head(md)
        if '<h1' not in md:
            t2, md2 = D.fix_title(md, title)
            # 找到“…བཞུགས་སོ།།”篇题就用；只找到正文第一句时，有文件名里的篇名就仍用文件名
            if '<h1' in md2 or not name or title == 'མཚན་མེད།': md = md2
        md = D.fix_heads(md)
        return re.sub(r'^title: .*$', lambda m: D.tidy_title(m.group(0)), md, count=1, flags=re.M)
    if ext == 'pages': text = pages_text(path)
    else: text = docx_text(path if ext == 'docx' else to_docx(path, tmp))
    head, short, paras = parse(text, name)
    return to_md(head, short, paras, order)

def main(plan):
    prefix = plan['prefix'].strip('/')
    root = os.path.join(HERE, '..', 'texts', prefix)
    pages = os.path.join(HERE, '..', prefix)
    tmp = tempfile.mkdtemp()
    try:
        for v in plan['vols']:
            d = os.path.join(root, v['slug']); os.makedirs(d, exist_ok=True)
            for f in os.listdir(d):
                if f.endswith('.md'): os.remove(os.path.join(d, f))
            for i, f in enumerate(v['files'], 1):
                md = convert(f['path'], f['name'], i, tmp)
                open(os.path.join(d, f'{i:02d}.md'), 'w', encoding='utf-8').write(P.space_shad(md))
            os.makedirs(os.path.join(pages, v['slug']), exist_ok=True)
            open(os.path.join(pages, v['slug'], 'index.md'), 'w', encoding='utf-8').write(
                f'---\nlayout: page\ntitle: {v["label"]}\n# 本函各篇：清单存放在 R2，来自 texts/{prefix}/{v["slug"]}/\nsearch: false\n'
                f'catalog:\n  style: list\n  texts: {prefix}/{v["slug"]}\n---\n\n<Catalog />\n')
            print(f'{prefix}/{v["slug"]}: {len(v["files"])} 篇')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__':
    main(json.load(open(sys.argv[1], encoding='utf-8')))
