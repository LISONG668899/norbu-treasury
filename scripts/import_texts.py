# ============================================================
# 把一套经文原稿（Apple Pages 的 .pages 或 Word 的 .docx）转成 texts/ 里的 .md
# ------------------------------------------------------------
# 用法：python3 scripts/import_texts.py <原稿文件夹> <网址前缀>
#   例：python3 scripts/import_texts.py "~/འབྲུག་ལུགས་ཆོས་མཛོད་ཆེན་མོ།" dpe-tshogs/druk-chos-mdzod
# 原稿文件夹里每一函一个子文件夹，名字里带函号，如 “VOLUM02.KHA  ཁ”；
# 每一篇一个文件，文件名以序号开头，如 “03KHA.pages”“04GAསྨིན་གྲོལ…pages”。
# 生成：texts/<网址前缀>/<函>/<序号>.md，例如 texts/dpe-tshogs/druk-chos-mdzod/kha/03.md
#
# 处理规则（不改动经文文字）：
#   · 第一段是篇名（༄༅། །……བཞུགས་སོ།།）；目录里显示去掉 ༄༅། ། 和 “ཞེས་བྱ་བ་བཞུགས་སོ།།” 的篇名
#   · 正文按 །། 分段；特别长的段落在句末（…ོ། །）再分开，方便手机阅读
#   · 去掉开头转码留下的乱码（如 $!#$&），不换行空格换成普通空格
# 需要：pip install cramjam python-docx
# ============================================================
import os, re, sys, zipfile, html

import cramjam
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_pktc import space_shad   # 垂符后补空格（藏文断句）

# ---------- 读 .pages（IWA：snappy 压缩的 protobuf）----------
def _varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1; r |= (c & 0x7f) << s; s += 7
        if c < 0x80: return r, i

def _unsnappy(data):
    out = bytearray(); i = 0
    while i < len(data):
        n = int.from_bytes(data[i + 1:i + 4], 'little'); i += 4
        out += bytes(cramjam.snappy.decompress_raw(data[i:i + n])); i += n
    return bytes(out)

def _fields(b):
    i = 0
    while i < len(b):
        k, i = _varint(b, i); f, t = k >> 3, k & 7
        if t == 0: v, i = _varint(b, i)
        elif t == 1: v = b[i:i + 8]; i += 8
        elif t == 5: v = b[i:i + 4]; i += 4
        elif t == 2: n, i = _varint(b, i); v = b[i:i + n]; i += n
        else: raise ValueError(t)
        yield f, t, v

def _objects(raw):
    i = 0
    while i < len(raw):
        n, i = _varint(raw, i); info = list(_fields(raw[i:i + n])); i += n
        for f, t, v in info:
            if f == 2:
                mi = {ff: x for ff, tt, x in _fields(v)}
                yield mi.get(1), raw[i:i + mi.get(3, 0)]; i += mi.get(3, 0)

def pages_text(path):
    best = ''
    raw = _unsnappy(zipfile.ZipFile(path).read('Index/Document.iwa'))
    for typ, payload in _objects(raw):
        if typ == 2001:                                   # TSWP 正文
            for f, t, v in _fields(payload):
                if f == 3:
                    s = v.decode('utf-8', 'replace')
                    if len(s) > len(best): best = s
    return best

def docx_text(path):
    import docx
    return '\n'.join(p.text for p in docx.Document(path).paragraphs)

# ---------- 分段 ----------
SENT_END = re.compile(r'(?<=[ཏསནའངརལདགབམ]ོ།) ?།?(?= ?[^\s།])')
def split_long(p, limit=2400):
    out = []
    while len(p) > limit:
        cut = None
        for m in re.finditer(r'[ཏསནའངརལདགབམ]ོ། །', p[limit // 2:limit * 2]):
            cut = limit // 2 + m.end()              # 在 “ོ། །” 之后断开（第二个垂符留在上一段末尾，下一段不以垂符开头）
            if cut >= limit * 0.6: break
        if not cut: break
        out.append(p[:cut].rstrip()); p = p[cut:].lstrip()
    out.append(p)
    return out

def parse(text, fallback_title=''):
    t = text.replace('\xa0', ' ').replace('\r', '\n')
    t = re.sub(r'^[^ༀ-࿿]+', '', t.strip())             # 开头乱码
    lines = [x.strip() for x in t.split('\n') if x.strip()]
    first = lines[0] if lines else ''
    if len(lines) > 1 and len(first) < 400:
        head, body = first, ' '.join(lines[1:])
    else:
        m = re.match(r'(.{0,300}?བཞུགས་སོ[།༎ ]*)', first)
        if m:
            head, body = m.group(1).strip(), (first[m.end():] + ' ' + ' '.join(lines[1:])).strip()
        else:
            head, body = '', ' '.join(lines)
    title = head or fallback_title
    if not title:
        m = re.match(r'(.{4,150}?།)', body)
        title = m.group(1) if m else body[:60]
    short = re.sub(r'^༄༅[།༎ ]*', '', title)
    short = re.sub(r'\s*(?:[ཞཅཤ]ེས་བྱ་བ(?:་|\s)?)?བཞུགས(?:་སོ)?[།༎ ]*$', '', short).strip()
    short = re.sub(r'[།༎ ]+$', '', short)
    short = re.sub(r'(?<!ང)་$', '', short)              # 句末不留 ་（ང 后照例保留）
    if not re.search(r'[ཀགཤ][ཱ-྄]*$', short): short += '།'   # ཀ ག ཤ 结尾照例不加 །
    paras = []
    for part in re.split(r'(?<=།།)\s*', body):
        part = part.strip()
        if part: paras += split_long(part)
    return head, short, paras

def to_md(head, short, paras, order):
    esc = lambda s: html.escape(s, quote=False)
    out = ['---', f'title: {short}', f'order: {order}', '---', '']
    if head: out += [f'<h1 class="rz-t-title">{esc(head)}</h1>', '']
    for p in paras: out += [f'<p class="bo">{esc(p)}</p>', '']
    return space_shad('\n'.join(out))

VOL = re.compile(r'VOLUM\d+\.([A-Z]+)', re.I)
def main(src, prefix):
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'texts', prefix)
    for d in sorted(os.listdir(src)):
        m = VOL.search(d)
        if not m: continue
        vol = m.group(1).lower()
        for f in sorted(os.listdir(os.path.join(src, d))):
            num = re.match(r'(\d+)', f)
            if not num or not f.endswith(('.pages', '.docx')): continue
            p = os.path.join(src, d, f)
            text = pages_text(p) if f.endswith('.pages') else docx_text(p)
            name_title = re.sub(r'^\d+[A-Za-z]*|\.(pages|docx)$', '', f).strip()
            head, short, paras = parse(text, name_title)
            out = os.path.join(root, vol, f'{num.group(1)}.md')
            os.makedirs(os.path.dirname(out), exist_ok=True)
            open(out, 'w', encoding='utf-8').write(to_md(head, short, paras, int(num.group(1))))
            print(f'{vol}/{num.group(1)}  {len(paras):4} 段  {short[:60]}')

if __name__ == '__main__':
    main(os.path.expanduser(sys.argv[1]), sys.argv[2].strip('/'))
