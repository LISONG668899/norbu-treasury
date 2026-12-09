# ============================================================
# 一部多函的 TibetDoc（.dct）丛书 → texts/<前缀>/vNNN/NN.md，并生成各函目录页
# ------------------------------------------------------------
# 用法：python3 scripts/import_dct_collection.py <网址前缀> <压缩包1.rar> [压缩包2.rar …]
#   例：python3 scripts/import_dct_collection.py dpe-tshogs/druk-chos-mdzod 上半.rar 下半.rar
# 压缩包里每函一个文件夹，名如 “VOLUM01.KA   ཀ”“VOLUME112 ZE ཟེ  སྙན་རྒྱུད་…”：
#   函号取文件夹里的数字（→ 网址 v001…），经龛上的字取文件夹名里的第一个藏文字（ཀ、ཀི、ཊ…）
# 每篇一个 .dct，文件名以序号开头（01KA.dct、11TSHEདཔལ་…dct）：按序号排，同号按文件名
# .dct 解码、篇题、小字、页码用 import_pktc.py 的办法；不加 PKTC 录入说明
# 生成：texts/<前缀>/vNNN/NN.md；<前缀>/vNNN/index.md；<前缀>/index.md 的函列表
# ============================================================
import os, re, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_pktc as P

P.SRC_NOTE = ''
HERE = os.path.dirname(os.path.abspath(__file__))

def tib_name(fn):
    t = ''.join(re.findall(r'[ༀ-࿿ ]+', re.sub(r'\.dct$', '', fn, flags=re.I))).strip()
    return t
P.name_title = lambda path: _names.get(path, '')
_names = {}

def fix_title(md, title):
    """没有居中篇题的：开头一到三段接起来、到“བཞུགས”为止的，当作篇题"""
    fm, _, body = md.partition('---\n\n')
    paras = re.findall(r'<p class="bo">(.*?)</p>\n\n', body)
    joined = ''
    for k, para in enumerate(paras[:3]):
        if '<' in para: break
        joined += para
        m = re.match(r'(.{0,400}?བཞུགས(?:་སོ)?[།༎ ]*)(.*)$', joined)
        if m:
            head, rest = m.group(1).strip(), m.group(2).strip()
            new = re.sub(r'title: .*', 'title: ' + P.short_title(head), fm, count=1)
            tail = body
            for q in paras[:k + 1]: tail = tail.replace(f'<p class="bo">{q}</p>\n\n', '', 1)
            if rest: tail = f'<p class="bo">{rest}</p>\n\n' + tail
            return P.short_title(head), new + '---\n\n' + f'<h1 class="rz-t-title">{head}</h1>\n\n' + tail
    # 仍然没有：目录里用正文第一句（到第一个“།”，最多六十字）作篇名
    if paras:
        plain = re.sub(r'<[^>]+>', '', paras[0])
        plain = re.sub(r'^[༄༅།༎\s]+', '', plain)
        first = re.split(r'\s*།', plain)[0].strip()
        if len(first) > 60: first = first[:60].rsplit('་', 1)[0]
        if first:
            first = first.rstrip('་') + ('' if re.search(r'[ཀགཤ]$', first) else '།')
            return first, re.sub(r'title: .*', 'title: ' + first, md, count=1)
    return title, md

def collect(rars):
    from unrar.cffi import rarfile
    tmp = tempfile.mkdtemp()
    vols = {}
    for src in rars:
        rf = rarfile.RarFile(src)
        for info in rf.infolist():
            n = info.filename
            if info.is_dir() or '__MACOSX' in n or not n.lower().endswith('.dct'): continue
            parts = n.split('/')
            k = [j for j, p in enumerate(parts) if re.match(r'VOLUM', p)]
            if not k: continue
            folder = parts[k[0]]
            num = int(re.match(r'VOLUM[E]?\s*(\d+)', folder).group(1))
            rest = re.sub(r'^VOLUM[E]?\s*\d+\s*\.?\s*', '', folder)
            label = (re.findall(r'[ཀ-ཬ][ཱ-྄ྐ-ྼ]*', rest) or [''])[0]
            v = vols.setdefault(num, {'label': label, 'files': []})
            p = os.path.join(tmp, f'{num:03d}_{len(v["files"]):04d}.dct')
            open(p, 'wb').write(rf.read(info))
            v['files'].append((parts[-1], p))
    return vols

def main(prefix, rars):
    vols = collect(rars)
    root = os.path.join(HERE, '..', 'texts', prefix)
    pages = os.path.join(HERE, '..', prefix)
    items = []
    for num in sorted(vols):
        v = vols[num]; slug = f'v{num:03d}'
        def key(x):
            m = re.match(r'\s*(\d+)', x[0])
            return (int(m.group(1)) if m else 9999, x[0])
        files = sorted(v['files'], key=key)
        d = os.path.join(root, slug); os.makedirs(d, exist_ok=True)
        for f in os.listdir(d):
            if f.endswith('.md'): os.remove(os.path.join(d, f))
        for i, (fn, p) in enumerate(files, 1):
            _names[p] = tib_name(fn)
            title, md = P.convert(p, i)
            if title == 'མཚན་མེད།':
                title, md = fix_title(md, title)
            md = re.sub(r'^title: .*$', lambda m: re.sub(r'\s+', ' ', m.group(0)), md, count=1, flags=re.M)
            open(os.path.join(d, f'{i:02d}.md'), 'w', encoding='utf-8').write(md)
        os.makedirs(os.path.join(pages, slug), exist_ok=True)
        open(os.path.join(pages, slug, 'index.md'), 'w', encoding='utf-8').write(
            f'---\nlayout: page\ntitle: {v["label"]}\n# 第 {num} 函：清单存放在 R2，来自 texts/{prefix}/{slug}/\nsearch: false\n'
            f'catalog:\n  style: list\n  texts: {prefix}/{slug}\n---\n\n<Catalog />\n')
        items.append(f'    - title: {v["label"]}\n      link: /{prefix}/{slug}/\n')
        print(f'{slug} {v["label"]}: {len(files)} 篇')
    return items

if __name__ == '__main__':
    prefix = sys.argv[1].strip('/')
    items = main(prefix, [os.path.expanduser(x) for x in sys.argv[2:]])
    idx = os.path.join(HERE, '..', prefix, 'index.md')
    s = open(idx, encoding='utf-8').read()
    head, _, _ = s.partition('  items:\n')
    open(idx, 'w', encoding='utf-8').write(head + '  items:\n' + ''.join(items) + '---\n\n<Catalog />\n')
