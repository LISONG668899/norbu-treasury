# ============================================================
# 把一部文集（གསུང་འབུམ）的压缩包转成 texts/ 里一篇篇的 .md
# ------------------------------------------------------------
# 用法：python3 scripts/import_gsung_bum.py <压缩包.zip> <网址前缀> [替换表.json]
#   例：python3 scripts/import_gsung_bum.py ~/ཀུན་མཁྱེན་བཀའ་འབུམ།.zip gsung-bum/padma-dkar-po
# 压缩包里每一函一个文件夹，名字里带函号（“༼ ཀ ༽” 或 “ཀ༽ KA”）；
# 每一篇一个文件（.docx / .doc / .rtf / .pages），文件名以序号开头（藏文或阿拉伯数字），
# 序号后常带 “ཀ ་་་ ཁ ༽” 这样的函号＋篇号。排序：先按序号，序号相同再按篇号字母。
# .doc / .rtf 先用 LibreOffice 转成 .docx。
# 替换表（可选）：{"函/没有序号的原文件名": "要替换的序号"}，用于“修订本”顶替同一篇。
# 生成：texts/<前缀>/<函>/<NN>.md，并打印每函篇数。
#
# 处理规则（不改动经文文字）：
#   · 篇名取开头的 “༄༅། །……བཞུགས་སོ།།” 行（跨行的会接起来）；篇名前的校对附记（如“བསྡུར་…”）不收
#   · 没有这样的篇名行时，用文件名里的篇名
#   · 分段、长段切分、目录显示的短篇名，与 import_texts.py 相同
# ============================================================
import html, json, os, re, subprocess, sys, tempfile, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_texts import docx_text, pages_text, split_long, space_shad

ALPHA = 'ཀཁགངཅཆཇཉཏཐདནཔཕབམཙཚཛཝཞཟའཡརལཤསཧཨ'
SLUG = ['ka', 'kha', 'ga', 'nga', 'ca', 'cha', 'ja', 'nya', 'ta', 'tha', 'da', 'na', 'pa', 'pha', 'ba', 'ma',
        'tsa', 'tsha', 'dza', 'wa', 'zha', 'za', 'a', 'ya', 'ra', 'la', 'sha', 'sa', 'ha', 'aa']
DIG = str.maketrans('༠༡༢༣༤༥༦༧༨༩', '0123456789')

def zname(info):
    n = info.filename
    if not info.flag_bits & 0x800:
        try: n = n.encode('cp437').decode('utf-8')
        except UnicodeError: pass
    return n

def vol_letter(folder):
    m = re.search(r'༼\s*([ཀ-ཨ])\s*༽', folder) or re.search(r'([ཀ-ཨ])\s*༽', folder)
    return m.group(1) if m else None

def text_key(name):
    """(序号, 篇号) —— 篇号：ཀ…ཨ 为 1–30，加 ི 为 31–60"""
    d = name.strip().translate(DIG)
    num = re.match(r'(\d+)', d)
    m = re.search(r'་་་+\s*([ཀ-ཨ])(ི?)\s*༽', name)
    sub = (ALPHA.index(m.group(1)) + 1 + (30 if m.group(2) else 0)) if m else 99
    return (int(num.group(1)) if num else 9999, sub)

def name_title(name):
    t = re.sub(r'\.(docx?|rtf|pages)$', '', name.strip())
    t = re.sub(r'的副本$', '', t)
    m = re.match(r'^[^༽]{0,30}༽', t)                  # “༡༡ ལ ་་་ ད ༽” “3 ཁ༽” 之类的函号篇号
    t = t[m.end():] if m else re.sub(r'^[\d༠-༩\s]+', '', t)
    t = re.sub(r'\s+(?:གསར་བསྣན|མཁས་དབང་?|མཁས་དབང་སངས་རྡོར|སངས་རྒྱས་རྡོ་རྗེ)།?$', '', t.strip())   # 文件名末尾的附注
    return t.strip()

HEAD_END = re.compile(r'བཞུགས(?:་སོ|(?=[།༎\s]|$))')
def parse(text, fallback):
    t = text.replace('\xa0', ' ').replace('\r', '\n').replace('\u000b', '\n')
    lines = [x.strip() for x in t.split('\n') if x.strip()]
    lines = [re.sub(r'^[^ༀ-࿿]+', '', x) if i == 0 else x for i, x in enumerate(lines)]
    lines = [x for x in lines if x]
    head, start = '', 0
    for i, x in enumerate(lines[:8]):
        if x.startswith('༄'):
            h, j = x, i
            while not HEAD_END.search(h) and j + 1 < len(lines) and j < i + 3 and len(h) < 300:
                j += 1; h += lines[j]
            m = re.match(r'(.*?བཞུགས(?:་སོ|(?=[།༎\s]|$))[།༎ ]*)(.*)$', h)
            core = re.sub(r'^[༄༅།༎\s]+', '', m.group(1)) if m else ''
            # 真正的篇名：不长，“།” 或 “། །” 最多两处（连篇名末尾）；否则是正文偈颂里碰巧有 “བཞུགས”，篇名改用文件名
            if m and len(core) < 220 and len(re.findall(r'།(?:\s*།)?', core)) <= 2:
                head, rest = m.group(1).strip(), m.group(2).strip()
                lines = ([rest] if rest else []) + lines[j + 1:]
            else:
                lines = lines[i:]
            start = 1
            break
    title = head or fallback
    short = re.sub(r'^[༄༅།༎\s]+', '', title)
    short = re.sub(r'\s*(?:[ཞཅཤ]ེས་བྱ་བ(?:་|\s)?)?བཞུགས(?:་སོ|ོ|་སྷོ|་སོྷ)?[།༎ ]*$', '', short).strip()
    short = re.sub(r'[།༎ ]+$', '', short)
    short = re.sub(r'(?<!ང)་$', '', short)
    short = re.sub(r'\s+', ' ', short)
    if not re.search(r'[ཀགཤ][ཱ-྄]*$', short): short += '།'
    body = ' '.join(lines)
    paras = []
    for part in re.split(r'(?<=།།)\s*', body):
        part = part.strip()
        if part: paras += split_long(part)
    return head, short, paras

def to_md(head, short, paras, order):
    esc = lambda s: html.escape(s, quote=False)
    out = ['---', f'title: {short}', f'order: {order}', '---', '']
    out += [f'<h1 class="rz-t-title">{esc(head or short)}</h1>', '']
    for p in paras: out += [f'<p class="bo">{esc(p)}</p>', '']
    return space_shad('\n'.join(out))

def main(zpath, prefix, replace=None):
    replace = replace or {}
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'texts', prefix)
    tmp = tempfile.mkdtemp()
    zf = zipfile.ZipFile(zpath)
    vols = {}
    for info in zf.infolist():
        n = zname(info)
        if '__MACOSX' in n or n.endswith('/') or not re.search(r'\.(docx?|rtf|pages)$', n, re.I): continue
        folder, fn = n.split('/')[-2], n.split('/')[-1]
        L = vol_letter(folder)
        if not L: print('跳过（认不出函号）:', n); continue
        lst = vols.setdefault(L, [])
        ext = fn.rsplit('.', 1)[-1].lower()
        p = os.path.join(tmp, f'{SLUG[ALPHA.index(L)]}_{len(lst):03d}.{ext}')
        open(p, 'wb').write(zf.read(info))
        if ext in ('doc', 'rtf'):
            subprocess.run(['soffice', '--headless', '--convert-to', 'docx', '--outdir', tmp, p],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            p = p.rsplit('.', 1)[0] + '.docx'
        lst.append((fn, p))
    for L in sorted(vols, key=ALPHA.index):
        slug = SLUG[ALPHA.index(L)]
        items = {}
        extra = []
        for idx, (fn, p) in enumerate(vols[L]):
            key = text_key(fn) + (idx,)
            rk = replace.get(f'{L}/{fn.strip()}')
            if rk is not None: key = (int(rk), -1, idx)          # 修订本排在同号原本之前，并顶替原本
            elif key[0] == 9999: extra.append((fn, p)); continue
            items[key] = (fn, p)
        if any(k[1] == -1 for k in items):                  # 顶替：去掉同号的原本
            for k in [k for k in items if k[1] == -1]:
                for k2 in [k2 for k2 in items if k2[0] == k[0] and k2[1] != -1]: del items[k2]
        seq = [items[k] for k in sorted(items)] + extra
        os.makedirs(os.path.join(root, slug), exist_ok=True)
        for f in os.listdir(os.path.join(root, slug)):
            if f.endswith('.md'): os.remove(os.path.join(root, slug, f))
        seen = set()
        n = 0
        for fn, p in seq:
            text = pages_text(p) if p.endswith('.pages') else docx_text(p)
            sig = text.strip()[:2000]
            if sig in seen: print(f'  {slug}: 重复，略过 {fn.strip()[:50]}'); continue
            seen.add(sig)
            n += 1
            head, short, paras = parse(text, name_title(fn))
            open(os.path.join(root, slug, f'{n:02d}.md'), 'w', encoding='utf-8').write(to_md(head, short, paras, n))
        print(f'{slug}: {n} 篇')

if __name__ == '__main__':
    main(os.path.expanduser(sys.argv[1]), sys.argv[2].strip('/'),
         json.load(open(sys.argv[3], encoding='utf-8')) if len(sys.argv) > 3 else None)
