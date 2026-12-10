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
        cut = para.find('<')                     # 篇题后面紧接小字等标签：只看标签之前的部分
        joined += para if cut < 0 else para[:cut]
        m = re.match(r'(.{0,400}?' + END2 + r')(.*)$', joined)
        if m:
            head, rest = m.group(1).strip(), m.group(2).strip() + ('' if cut < 0 else ' ' + para[cut:])
            rest = rest.strip()
            new = re.sub(r'title: .*', 'title: ' + P.short_title(head), fm, count=1)
            tail = body
            for q in paras[:k + 1]: tail = tail.replace(f'<p class="bo">{q}</p>\n\n', '', 1)
            if rest: tail = f'<p class="bo">{rest}</p>\n\n' + tail
            return P.short_title(head), new + '---\n\n' + f'<h1 class="rz-t-title">{head}</h1>\n\n' + tail
        if cut >= 0: break
    # 仍然没有：目录里用正文第一句（到第一个“།”，最多六十字）作篇名
    if paras:
        plain = re.sub(r'<[^>]+>', '', paras[0])
        plain = re.sub(r'^[༄༅།༎\s]+', '', plain)
        segs = [x.strip() for x in re.split(r'\s*།', plain) if len(x.strip()) >= 8]
        first = segs[0] if segs else ''
        if len(first) > 60: first = first[:60].rsplit('་', 1)[0]
        if first:
            first = first.rstrip('་') + ('' if re.search(r'[ཀགཤ]$', first) else '།')
            return first, re.sub(r'title: .*', 'title: ' + first, md, count=1)
    return title, md

END = r'བཞུགས(?:་སོ|སོ)?\s*[།༎]+[\s།༎]*'
END2 = r'བཞུགས(?:་པ(?:འི་དབུ་ཕྱོགས)?་ལགས་སོ|་སོ|སོ)?\s*[།༎]+[\s།༎]*'

def drop_chars(para, n):
    """去掉段首 n 个字（标签不计），若切在小字里，余下部分补上小字开头"""
    out, i, cnt, open_span = '', 0, 0, False
    while i < len(para) and cnt < n:
        if para[i] == '<':
            j = para.index('>', i) + 1; tag = para[i:j]
            open_span = tag.startswith('<span')
            i = j; continue
        cnt += 1; i += 1
    rest = para[i:].lstrip()
    if open_span and not rest.startswith('</span>'): rest = '<span class="yig-chung">' + rest
    elif rest.startswith('</span>'): rest = rest[7:].lstrip()
    return rest

def fix_heads(md):
    """篇题被截断或跨段：h1 以“བཞུགས”断在词中间（下段以“་”开头），或 h1 里没有“བཞུགས”而下段开头有，接回来"""
    fm, sep, body = md.partition('---\n\n')
    m = re.match(r'(<p class="rz-t-author">.*?</p>\n\n)*<h1 class="rz-t-title">(.*?)</h1>\n\n', body)
    if not m: return md
    head = m.group(2); rest = body[m.end():]
    core = re.sub(r'^[༄༅།༎\s]+', '', head)
    garbage = '་' not in core and ' ' not in core and len(core) > 25            # 无音节点的乱码行
    verse = len(re.findall(r'།\s*།?', core)) >= 3 and not re.search(END2 + '$', core)   # 偈颂误作篇题
    if (garbage or verse) and not re.search('གླེགས་བམ', core):
        pre = m.group(1) or ''
        t, md2 = fix_title(fm + sep + pre + f'<p class="bo">{head}</p>\n\n' + rest, 'མཚན་མེད།')
        return md2
    pm = re.match(r'<p class="bo">(.*?)</p>\n\n', rest)
    changed = False
    if pm:
        para = pm.group(1)
        plain = re.sub(r'<[^>]+>', '', para)
        cut = head.endswith('བཞུགས') and plain.startswith('་')
        if cut and len(plain) < 40 and '<' not in para:      # 篇题末尾“…བཞུགས”＋“་པ་ལགས་སོ།།”之类断到下一段：整段接回篇题
            head2 = head + para
            fm2 = re.sub(r'^title: .*$', 'title: ' + P.short_title(head2), fm, count=1, flags=re.M)
            return fix_heads(fm2 + sep + (m.group(1) or '') + f'<h1 class="rz-t-title">{head2}</h1>\n\n' + rest[pm.end():])
        if cut and re.search(r'[།༔]\s*\S', core):            # 偈颂/正文里的“བཞུགས”被当成篇题末尾：退回正文
            t, md2 = fix_title(fm + sep + (m.group(1) or '') + f'<p class="bo">{head}{para}</p>\n\n' + rest[pm.end():], 'མཚན་མེད།')
            return md2
        missing = not re.search(END, head) and re.search(END, plain[:300])
        if cut or missing:
            mm = re.match(r'(.{0,500}?' + END2 + r')', head + plain, re.S)
            if mm and len(mm.group(1)) > len(head):
                n = len(mm.group(1)) - len(head)            # 从段里取走的字数（不计标签）
                tail = drop_chars(para, n)
                head = mm.group(1).strip()
                rest = (f'<p class="bo">{tail}</p>\n\n' if re.sub(r'<[^>]+>', '', tail).strip() else '') + rest[pm.end():]
                changed = True
            elif cut:
                # “བཞུགས”其实是正文里的词（如 བཞུགས་པའི），这篇没有篇题：放回正文
                pre = m.group(1) or ''
                body2 = pre + f'<p class="bo">{head}{para}</p>\n\n' + rest[pm.end():]
                t, md2 = fix_title(fm + sep + body2, 'མཚན་མེད།')
                return md2
    title = re.search(r'^title: (.*)$', fm, re.M).group(1)
    if changed:
        title = P.short_title(head)
    # 每函的目录（“…གླེགས་བམ་…པའི་ནང་”）：篇名作“དཀར་ཆག”，排在最前
    if re.search(r'གླེགས་བམ', head) and (re.match(r'(?:[༄༅།༎\s]*)དོན་བརྒྱུད', head) or len(md) < 12000):
        title = 'དཀར་ཆག'; fm = re.sub(r'^order: .*$', 'order: 0', fm, flags=re.M); changed = True
    if not changed: return md
    fm = re.sub(r'^title: .*$', 'title: ' + re.sub(r'\s+', ' ', title).replace('\\', ''), fm, count=1, flags=re.M)
    pre = m.group(1) or ''
    return fm + sep + pre + f'<h1 class="rz-t-title">{head}</h1>\n\n' + rest

def tidy_title(line):
    t = re.sub(r'\s+', ' ', line)
    t2 = re.sub(r'(?:\s*[ཞཅཤ]ེས་བྱ་བ(?:་|\s)?)?བཞུགས་པ(?:འི་དབུ་ཕྱོགས)?་ལགས་སོ[།༎ ]*$', '', t)
    t2 = re.sub(r'(?:\s*[ཞཅཤ]ེས་བྱ་བ(?:་|\s)?)?བཞུགས(?:་པ(?:འི་དབུ་ཕྱོགས)?)?་ལགས(?:་སོ|་སྷོ)?(?:་ཨང)?[།༎ ]*$', '', t2)
    if t2 != t: t = t2.rstrip('་') + '།'
    return t

KFILE = re.compile(r'^\s*\d+\s*[A-Za-z#]*\s*\.?\s*[Kk]\s*2?(?:[\u0F00-\u0FFF]|$)')
def is_label(fn, path):
    """每函的“目录签”（文件名带 .K / K2，内容是“…གླེགས་བམ་…པའི་ནང་ …ལ་ལྡེབ། 页码”），是印刷辅助页，不是经文"""
    stem = re.sub(r'\.dct$', '', fn, flags=re.I)
    if KFILE.match(stem): return True
    txt = ''.join(P.decode(l) for l in P.body(path)[:6])
    return 'གླེགས་བམ' in txt[:600] and 'ལྡེབ' in txt and len(txt) < 8000

def select(files):
    """去掉目录签；同一序号既有原本又有修订本（文件名含“བཅོས”）时只留修订本"""
    files = [(fn, p) for fn, p in files if not is_label(fn, p)]
    num = lambda fn: (re.match(r'\s*(\d+)', fn) or [None, None])[1]
    revised = {num(fn) for fn, _ in files if 'བཅོས' in fn}
    out = []
    for fn, p in files:
        plain = not re.sub(r'\.dct$', '', fn, flags=re.I).strip().lstrip('0123456789').strip(' .#ABCDEFGHIJKLMNOPQRSTUVWXYZ')
        if num(fn) in revised and plain: 
            print('  只留修订本，略去', fn); continue
        out.append((fn, p))
    return out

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
    return vols, tmp

def main(prefix, rars):
    vols, tmp = collect(rars)
    root = os.path.join(HERE, '..', 'texts', prefix)
    pages = os.path.join(HERE, '..', prefix)
    items = []
    for num in sorted(vols):
        v = vols[num]; slug = f'v{num:03d}'
        def key(x):
            m = re.match(r'\s*(\d+)', x[0])
            return (int(m.group(1)) if m else 9999, x[0])
        files = select(sorted(v['files'], key=key))
        d = os.path.join(root, slug); os.makedirs(d, exist_ok=True)
        for f in os.listdir(d):
            if f.endswith('.md'): os.remove(os.path.join(d, f))
        for i, (fn, p) in enumerate(files, 1):
            _names[p] = tib_name(fn)
            title, md = P.convert(p, i)
            if title == 'མཚན་མེད།' or ('<h1' not in md and len(title) < 8):
                title, md = fix_title(md, title)
            md = fix_heads(md)
            md = re.sub(r'^title: .*$', lambda m: tidy_title(m.group(0)), md, count=1, flags=re.M)
            open(os.path.join(d, f'{i:02d}.md'), 'w', encoding='utf-8').write(P.space_shad(md))
        os.makedirs(os.path.join(pages, slug), exist_ok=True)
        open(os.path.join(pages, slug, 'index.md'), 'w', encoding='utf-8').write(
            f'---\nlayout: page\ntitle: {v["label"]}\n# 第 {num} 函：清单存放在 R2，来自 texts/{prefix}/{slug}/\nsearch: false\n'
            f'catalog:\n  style: list\n  texts: {prefix}/{slug}\n---\n\n<Catalog />\n')
        items.append(f'    - title: {v["label"]}\n      link: /{prefix}/{slug}/\n')
        print(f'{slug} {v["label"]}: {len(files)} 篇')
    import shutil; shutil.rmtree(tmp, ignore_errors=True)
    return items

if __name__ == '__main__':
    prefix = sys.argv[1].strip('/')
    items = main(prefix, [os.path.expanduser(x) for x in sys.argv[2:]])
    idx = os.path.join(HERE, '..', prefix, 'index.md')
    s = open(idx, encoding='utf-8').read()
    head, _, _ = s.partition('  items:\n')
    open(idx, 'w', encoding='utf-8').write(head + '  items:\n' + ''.join(items) + '---\n\n<Catalog />\n')
