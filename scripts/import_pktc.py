#!/usr/bin/env python3
"""
把 PKTC（Padma Karpo Translation Committee）录入的 TibetDoc 文件（.dct）转成 texts/ 下的经文 .md。
用法：python3 scripts/import_pktc.py <解压后的目录> dpe-tshogs/gdams-ngag-mdzod

.dct 的藏文用 TCC 旧字体编码（Tibetan Machine 及 Skt1–4 五个字体）：
  · 普通字节 = TibetanMachine 字形；\\x11/\\x12/\\x13/\\x14/\\x15 + 字节 = 第 1–5 个字体的字形
  · \\x19 + 小写字母 = 格式开关：s 小字（注释、科判），e 居中；\\x19 + 高位字节、\\x17 + 字节、\\x1b + 字节 = 排版参数，略去
  · \\x0b = 换行；正文中的 ༼༡༢༣༽ = 原书页码
字形→Unicode 对照表 scripts/pktc_tm.json：把 PKTC 字体的每个字形与 Tibetan Machine Uni 的字形逐一比对得出。
"""
import html, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, 'pktc_tm.json'), encoding='utf-8'))
FONTS = {0x11: 'TIMN', 0x12: 'TIMS1', 0x13: 'TIMS2', 0x14: 'TIMS3', 0x15: 'TIMS4'}
SMALL, CENTER = '', ''          # 内部记号：小字开关、居中开关

VOLS = 'ka kha ga nga ca cha ja nya ta tha da na pa pha ba ma tsa tsha'.split()
TIBNUM = str.maketrans('0123456789', '༠༡༢༣༤༥༦༧༨༩')
SRC_NOTE = ('<p class="rz-src">ཡིག་ཆ་འདི་ PKTC (Padma Karpo Translation Committee) ནས་གློག་ཀླད་དུ་བསྒྲིགས་པ་ཡིན། '
            '· Text input by PKTC (Padma Karpo Translation Committee)</p>')


# 藏文断句：垂符（། ༎ 等）紧接下一个字时补一个空格；与 texts.mjs 的 shadSpace 同一规则，所有导入脚本都用它
SHAD_GAP = re.compile(r'(?<=[\u0F40-\u0FBC\u0F0B])([\u0F0D-\u0F11]+)(?=[\u0F40-\u0F6C])')
def space_shad(s):
    return SHAD_GAP.sub(r'\1 ', s)

def glyph(font, code):
    return T[font].get(str(code), '')


def decode(b: bytes) -> str:
    out, i, n = [], 0, len(b)
    while i < n:
        c = b[i]
        if c in FONTS and i + 1 < n:
            out.append(glyph(FONTS[c], b[i + 1])); i += 2; continue
        if c in (0x17, 0x1b) and i + 1 < n:
            i += 2; continue
        if c == 0x19 and i + 1 < n:
            d = chr(b[i + 1])
            out.append(SMALL if d == 's' else CENTER if d == 'e' else '')
            i += 2; continue
        if c == 0x0b:
            out.append('\n'); i += 1; continue
        if c < 0x20:
            i += 1; continue
        out.append(' ' if c == 0x20 else glyph('TIMN', c)); i += 1
    s = ''.join(out)
    s = re.sub('[-]', '', s)    # 少数无对应字符的私用区字形
    return s


def body(path):
    b = open(path, 'rb').read()
    return [l.split(b'\t', 2)[2] for l in b.split(b'\r\n')
            if l[:2] == b'1\t' and l.count(b'\t') >= 2 and not l.startswith(b'1\t5\t')]


def short_title(head):
    s = re.sub(r'༼[^༽]*༽', '', head)
    s = re.sub(r'^[༄༅།༎\s]*', '', s)
    s = re.sub(r'\s*(?:[ཞཅཤ]ེས་བྱ་བ(?:་|\s)?)?བཞུགས(?:་སོ)?[།༎\s]*$', '', s).strip()
    s = re.sub(r'[།༎\s]+$', '', s)
    s = re.sub(r'(?<!ང)་$', '', s)
    if s and not re.search(r'[ཀགཤ][ཱ-྄]*$', s):
        s += '།'
    return s


def split_long(p, target=1200):
    """长段落分开，方便手机阅读：优先在 ༈ 前，其次在 “…ོ། །” 句末，再次在任一 “། ” 后断开"""
    out = []
    pats = [re.compile('(?=༈)'), re.compile('(?<=ོ།)[ \ue000]*(?=།)'), re.compile('(?<=ོ། )'), re.compile('(?<=། )|(?<=༔ )|(?<=།།)')]
    while len(p) > target * 1.6:
        cut = None
        win = p[target // 2: target * 2]
        for pat in pats:
            best = None
            for m in pat.finditer(win):
                pos = target // 2 + m.end()
                if best is None or abs(pos - target) < abs(best - target):
                    best = pos
            if best and best > 200:
                cut = best
                break
        if not cut:
            break
        out.append(p[:cut].rstrip(' ')); p = p[cut:].lstrip(' ')
    out.append(p)
    return out


def render(text, small):
    """把带 SMALL 记号和页码的一段文字变成 HTML；返回 (html, 段末的小字状态)"""
    parts, buf = [], []
    def flush():
        if buf:
            t = html.escape(''.join(buf), quote=False)
            t = re.sub(r'༼([༠-༩]+)༽', r'<span class="rz-pg">\1</span>', t)
            parts.append(f'<span class="yig-chung">{t}</span>' if small else t)
            buf.clear()
    for ch in text:
        if ch == SMALL:
            flush(); small = not small
        else:
            buf.append(ch)
    flush()
    return ''.join(parts), small


def name_title(path):
    """没有篇题时，用文件名（威利转写）转成藏文作篇题"""
    import pyewts
    n = re.sub(r'^\d+_\d+_|\.dct$', '', os.path.basename(path), flags=re.I)
    if '~' in n or not n.strip():
        return ''
    return pyewts.pyewts().toUnicode(n.strip())


def convert(path, order):
    raw = '\n'.join(decode(l) for l in body(path))
    lines = [x.strip() for x in raw.split('\n')]
    # 居中开关：开头连续居中的行是篇题（第一行）和副题
    centered, cen, items = [], False, []
    for ln in lines:
        is_c = cen or CENTER in ln
        cen ^= ln.count(CENTER) % 2 == 1
        ln = ln.replace(CENTER, '')
        if ln.replace(SMALL, '').strip():
            items.append((ln, is_c))
    head_lines = []
    # 篇首单独一行的吉祥语（如 ཨཱསྟི།）不算篇题
    while items and items[0][1] and len(items[0][0].replace(SMALL, '').strip()) < 16 and len(items) > 1 and items[1][1]:
        items.pop(0)
    while items and items[0][1] and len(head_lines) < 3 and len(items[0][0]) < 400:
        head_lines.append(items.pop(0)[0])
    # 篇题折成两三行时（第一行没有“བཞུགས”，后面某行有），合成一行
    for k in range(1, len(head_lines)):
        if 'བཞུགས' not in head_lines[0] and 'བཞུགས' in head_lines[k] and not re.search(r'[།༔]\s*$', head_lines[k - 1].replace(SMALL, '')):
            head_lines = [''.join(x.strip() for x in head_lines[:k + 1])] + head_lines[k + 1:]
            break
    # 篇题前有一行丛书名（如 ༈ ངམ་རྫོང་སྙན་བརྒྱུད་གྲས།）：篇题取有“བཞུགས”的那行，丛书名放在篇题上方
    pre = []
    if head_lines and 'བཞུགས' not in head_lines[0]:
        for k in range(1, len(head_lines)):
            if 'བཞུགས' in head_lines[k]:
                pre, head_lines = head_lines[:k], head_lines[k:]
                break
    if not head_lines and items:          # 没有居中标记：取到“བཞུགས་སོ”为止作篇题
        first = items[0][0]
        plain = first.replace(SMALL, '')
        m = re.match(r'(.{0,300}?བཞུགས(?:་སོ)?[།༎ ]*)', plain)
        if m:
            # 在原文（含小字记号）里找到相同位置
            k, cnt = 0, 0
            while cnt < m.end() and k < len(first):
                if first[k] != SMALL: cnt += 1
                k += 1
            rest = first[k:]
            if first[:k].count(SMALL) % 2: rest = SMALL + rest
            head_lines = [first[:k]]
            items[0] = (rest, False)
    head = head_lines[0].replace(SMALL, '').strip() if head_lines else ''
    # 页码放在篇题前面时，挪进正文开头
    pg = re.match(r'\s*(༼[༠-༩]+༽)', head)
    lead = pg.group(1) if pg else ''
    head = re.sub(r'༼[༠-༩]+༽', '', head).strip()
    title = short_title(head) if head else ''
    if order == 0:
        title = 'དཀར་ཆག'
    elif not title:
        title = short_title(name_title(path)) or 'མཚན་མེད།'
    out = ['---', f'title: {title}', f'order: {order}', '---', '']
    for sub in pre:
        h, _ = render(sub.replace(SMALL, '').strip(), False)
        out += [f'<p class="rz-t-author">{h}</p>', '']
    if head:
        out += [f'<h1 class="rz-t-title">{html.escape(head, quote=False)}</h1>', '']
    for sub in head_lines[1:]:
        h, _ = render(sub.replace(SMALL, '').strip(), False)
        out += [f'<p class="rz-t-author">{h}</p>', '']
    small = False
    first = True
    for ln, _ in items:
        if first and lead:
            ln = lead + ln; first = False
        for chunk in split_long(ln.strip()):
            h, small2 = render(chunk, small)
            if h.strip():
                out += [f'<p class="bo">{h}</p>', '']
            small = small2
    out += [SRC_NOTE, '']
    return title, space_shad('\n'.join(out))


def main(src, prefix):
    root = os.path.join(HERE, '..', 'texts', prefix)
    for d in sorted(os.listdir(src)):
        m = re.match(r'(\d+)_.*_TibetDoc$', d)
        if not m or not os.path.isdir(os.path.join(src, d)):
            continue
        vol = VOLS[int(m.group(1)) - 1]
        vdir = os.path.join(root, vol)
        os.makedirs(vdir, exist_ok=True)
        for f in os.listdir(vdir):
            if f.endswith('.md'):
                os.remove(os.path.join(vdir, f))
        for f in sorted(os.listdir(os.path.join(src, d))):
            n = re.match(r'\d+_(\d+)_', f)
            if not n or not f.lower().endswith('.dct'):
                continue
            order = int(n.group(1))
            title, md = convert(os.path.join(src, d, f), order)
            open(os.path.join(vdir, f'{order:02d}.md'), 'w', encoding='utf-8').write(md)
            print(f'{vol}/{order:02d}  {title[:70]}')


if __name__ == '__main__':
    main(os.path.expanduser(sys.argv[1]), sys.argv[2].strip('/'))
