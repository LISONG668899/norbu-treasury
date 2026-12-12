#!/usr/bin/env python3
# ============================================================
# 把佛陀法藏（dharma-trove）已整理好的藏文文集转成 texts/ 里一篇篇的 .md（只取藏文，不要中文译名）。
# 先在 dharma-trove 里用 scripts/collections_build.py 的 build_collection 生成 canon 格式（catalog.json + 每段 JSON）。
#
# 用法：python3 scripts/import_dt_collection.py works <canon 目录> <网址前缀>
#         已分篇的文集（蒋扬钦哲旺波全集：catalog 每条就是一篇）
#       python3 scripts/import_dt_collection.py toc <canon 目录> <网址前缀> <篇目 toc.json>
#         按函整理、逐页 OCR 的文集（麦彭仁波切全集）：按 dharma-trove 的篇目（每篇起始的扫描图号）分篇
# 生成：texts/<前缀>/vNN/NN.md，以及目录页 <前缀>/index.md（经龛）与 <前缀>/vNN/index.md
# 每函的经龛字母依次 ཀ ཁ ག …（与《竹巴教法大宝藏》相同）
# ============================================================
import html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_pktc import space_shad
from import_texts import split_long

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
LETTERS = 'ཀ ཁ ག ང ཅ ཆ ཇ ཉ ཏ ཐ ད ན པ ཕ བ མ ཙ ཚ ཛ ཝ ཞ ཟ འ ཡ ར ལ ཤ ས ཧ ཨ ཀི ཁི གི ངི ཅི ཆི ཇི ཉི ཏི ཐི'.split()
HEAD = re.compile(r'^\s*(༄[༅༄]*[།༎ ]+(?:(?!༄)[^\n]){4,300}?བཞུགས(?:་སོ)?[།༎ ]*)')
esc = lambda s: html.escape(s, quote=False)


def clean(t):
    t = t.replace('\xa0', ' ')
    t = re.sub(r'[ \t]+', ' ', t)
    return t.strip()


def fix_title(t):
    t = clean(t)
    t = re.sub(r'[།༎\s]+$', '', t)
    t = re.sub(r'(?<!ང)་$', '', t)
    return t if re.search(r'[ཀགཤ][ཱ-྄]*$', t) else t + '།'


def write_text(path, title, order, body):
    """body：整篇正文（各页连成一串）。篇首若有“༄༅། །……བཞུགས་སོ”就作大标题，其余按长度在“ོ། །”处分段"""
    body = clean(body)
    m = HEAD.match(body)
    head = m.group(1).strip() if m else ''
    if head: body = body[m.end():].strip()
    out = ['---', f'title: {title}', f'order: {order}', '---', '']
    out += [f'<h1 class="rz-t-title">{esc(head or title)}</h1>', '']
    for p in split_long(body):
        if p.strip(): out += [f'<p class="bo">{esc(p.strip())}</p>', '']
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', encoding='utf-8').write(space_shad('\n'.join(out)))


def pages_of(src, entry):
    paras = []
    for k in range(1, len(entry['parts']) + 1):
        paras += json.load(open(os.path.join(src, entry['t'], f'{k}.json'), encoding='utf-8'))['paras']
    return paras


def page_no(label):
    m = re.search(r'(\d+)\s*$', label)
    return int(m.group(1)) if m else -1


def write_pages(prefix, title, vols):
    """vols：[(函序, 篇数)]；写目录页"""
    base = os.path.join(ROOT, prefix)
    items = ''.join(f'    - title: {LETTERS[v - 1]}\n      link: /{prefix}/v{v:02d}/\n' for v, _ in vols)
    os.makedirs(base, exist_ok=True)
    open(os.path.join(base, 'index.md'), 'w', encoding='utf-8').write(
        f'---\nlayout: page\ntitle: {title}\n# 取自佛陀法藏整理的藏文本（scripts/import_dt_collection.py 导入），只收藏文\n'
        f'search: false\ncatalog:\n  style: shrine\n  items:\n{items}---\n\n<Catalog />\n')
    for v, n in vols:
        d = os.path.join(base, f'v{v:02d}'); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.md'), 'w', encoding='utf-8').write(
            f'---\nlayout: page\ntitle: {LETTERS[v - 1]}\n# 第 {v} 函（{n} 篇）：清单存放在 R2，来自 texts/{prefix}/v{v:02d}/\n'
            f'search: false\ncatalog:\n  style: list\n  texts: {prefix}/v{v:02d}\n---\n\n<Catalog />\n')


def works(src, prefix, title):
    cat = json.load(open(os.path.join(src, 'catalog.json'), encoding='utf-8'))
    count = {}
    for e in cat:
        v = e['volume']; n = count.get(v, 0) + 1; count[v] = n
        body = ' '.join(t for _, t in pages_of(src, e))
        write_text(os.path.join(ROOT, 'texts', prefix, f'v{v:02d}', f'{n:03d}.md'), fix_title(e['title']), n, body)
    write_pages(prefix, title, sorted(count.items()))
    print(prefix, sum(count.values()), '篇', len(count), '函')


def toc(src, prefix, title, toc_file):
    cat = {e['volume']: e for e in json.load(open(os.path.join(src, 'catalog.json'), encoding='utf-8'))}
    vols = []
    for vol in json.load(open(toc_file, encoding='utf-8')):
        v = vol['volume']; e = cat[v]
        pages = [(page_no(l), clean(t)) for l, t in pages_of(src, e)]
        # 逐页 OCR 带书眉（单页“མི་ཕམ་བཀའ་འབུམ།”，双页是篇名简称）：每页开头那一小段若在本函反复出现（≥3 页），就是书眉，去掉
        first = lambda t: (re.match(r'^([^།]{1,40}།)\s*', t) or [None])[0]
        freq = {}
        for _, t in pages:
            f = first(t)
            if f and not f.startswith('༄'): freq[f.strip()] = freq.get(f.strip(), 0) + 1
        pages = [(p, t[len(first(t)):] if first(t) and freq.get(first(t).strip(), 0) >= 3 else t) for p, t in pages]
        items = [it for it in vol['items'] if it.get('img')]
        items.sort(key=lambda it: it['img'])
        n = 0
        for i, it in enumerate(items):
            a = it['img']; b = items[i + 1]['img'] if i + 1 < len(items) else 10 ** 9
            body = ' '.join(t for p, t in pages if a <= p < b)
            if not body.strip(): continue
            n += 1
            write_text(os.path.join(ROOT, 'texts', prefix, f'v{v:02d}', f'{n:03d}.md'), fix_title(it['bo']), n, body)
        vols.append((v, n))
    write_pages(prefix, title, vols)
    print(prefix, sum(n for _, n in vols), '篇', len(vols), '函')


if __name__ == '__main__':
    mode, src, prefix = sys.argv[1], sys.argv[2], sys.argv[3].strip('/')
    if mode == 'works': works(src, prefix, sys.argv[4])
    else: toc(src, prefix, sys.argv[5], sys.argv[4])
