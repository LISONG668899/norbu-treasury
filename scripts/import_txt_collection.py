# ============================================================
# 把“古文新映”这类 .txt 文集（每篇一个 .txt，附 .g2.0f.txt 译文）转成 texts/ 里的 .md，只取藏文
# ------------------------------------------------------------
# 用法：python3 scripts/import_txt_collection.py <压缩包.rar|.zip|目录> <网址前缀> [分函.json]
#   例：python3 scripts/import_txt_collection.py 01帝洛巴文集.rar druk-gsung-bum/tilopa
# 分函：默认按子文件夹分函（marpa01、marpa02 → ཀ、ཁ）；没有子文件夹的整部算一函 ཀ。
#   分函.json 可另行指定：[[篇号前缀, …], …] 每个子列表一函；篇号前缀写文件名开头（如 "milarepa02"），
#   写成 "milarepa01@1" 表示只取该篇页码第一段为 1 的部分（一篇跨两函时用）。
# 处理：
#   · 只取 .txt，不取 .g2.0f.txt（汉英译文）和目录文件
#   · 去掉第一行（汉文书名＋编号）、页码行（如 1-1-2a）、末尾“目錄”以下、任何含汉字的行
#   · 版本校注保持原样：“ཀ(ཁ)” 括号里是校正，“+…+” 是原本衍文
#   · 原文按刻本逐行断开，这里接回成段；篇名页上的重复（校勘本）一行不收
#   · 分段、篇名、长段切分与 import_gsung_bum.py 相同
# ============================================================
import difflib, json, os, re, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_gsung_bum import parse, to_md, SLUG
from import_texts import split_long

PAGE = re.compile(r'^\s*\d+-\d+-\d+[ab]\s*$')
CJK = re.compile(r'[㐀-鿿＀-￯]')

def extract(src):
    if os.path.isdir(src): return src
    tmp = tempfile.mkdtemp()
    if src.lower().endswith('.rar'):
        from unrar.cffi import rarfile
        rf = rarfile.RarFile(src)
        for info in rf.infolist():
            if info.is_dir(): continue
            p = os.path.join(tmp, info.filename)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'wb').write(rf.read(info))
    else:
        import zipfile; zipfile.ZipFile(src).extractall(tmp)
    return tmp

def texts_in(root):
    out = []
    for d, _, fs in os.walk(root):
        for f in fs:
            if f.endswith('.txt') and not f.endswith('.g2.0f.txt') and re.match(r'[a-z]+\d', f):
                out.append(os.path.join(d, f))
    return sorted(out, key=lambda p: os.path.basename(p))

def join_lines(lines):
    s = ''
    for x in lines:
        x = x.strip()
        if not x: continue
        # 行尾是单个“།”（不是“། །”）时补一个空格；“། །”之后直接接下一句
        if s and ((s[-1] in '།༔༎' and not re.search(r'[།༔]\s*[།༔]$', s)) or x[0] in '༄༈'): s += ' '
        s += x
    return s

def core(x):
    x = re.sub(r'\([^)]*\)', '', x)
    x = re.sub(r'^[\[༄༅།༎\s]+', '', x)
    x = re.sub(r'\s*(?:བཞུགས(?:་སོ)?)?[།༎\s]*$', '', x)
    return x

def similar(a, b):
    return difflib.SequenceMatcher(None, core(a), core(b)).ratio() > 0.75

def clean(raw, part=None):
    """返回 (篇名行, 正文)；篇名行取文件首行的藏文篇名，正文开头与篇名相同的行（篇名页）不收"""
    lines = raw.replace('\ufeff', '').replace('\r', '').split('\n')
    while lines and not lines[0].strip(): lines.pop(0)
    head = lines[0] if lines else ''
    title = ''.join(re.findall(r'[\u0F00-\u0FFF ]+', head)).strip()
    body, cur = [], None
    for x in lines[1:]:
        t = x.strip()
        if t in ('目錄', '目录'): break
        if PAGE.match(t):
            cur = int(t.split('-')[0]); continue
        if part is not None and cur != part: continue
        if CJK.search(t) or not re.search(r'[\u0F00-\u0FFF]', t): continue
        if re.fullmatch(r'༼\s*[ཀ-ཨ]\s*༽', t): continue            # 函号
        body.append(t)
    first = ''
    while body and len(body[0]) < 400 and (similar(body[0], title) or (part and body[0].startswith('༄') and not first)):
        first = first or body[0]; body.pop(0)
    return (first if first.startswith('༄') else title), title, join_lines(body)

def main(src, prefix, plan=None):
    root = extract(src)
    files = texts_in(root)
    if plan:
        vols = []
        for group in plan:
            v = []
            for key in group:
                k, _, part = key.partition('@')
                v += [(f, int(part) if part else None) for f in files if os.path.basename(f).startswith(k)]
            vols.append(v)
    else:
        by = {}
        for f in files: by.setdefault(os.path.dirname(f), []).append((f, None))
        vols = [by[d] for d in sorted(by)]
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'texts', prefix)
    for vi, v in enumerate(vols):
        d = os.path.join(out, SLUG[vi]); os.makedirs(d, exist_ok=True)
        for f in os.listdir(d):
            if f.endswith('.md'): os.remove(os.path.join(d, f))
        for n, (f, part) in enumerate(v, 1):
            head, title, body = clean(open(f, encoding='utf-8-sig').read(), part)
            src = head if part else (title or head)            # 一篇分成几函时，用各函自己的篇名
            _, short, _ = parse(src, src)
            paras = [q for x in re.split(r'(?<=།།)\s*', body) if x.strip() for q in split_long(x.strip())]
            open(os.path.join(d, f'{n:02d}.md'), 'w', encoding='utf-8').write(to_md(head, short, paras, n))
        print(f'{SLUG[vi]}: {len(v)} 篇')

if __name__ == '__main__':
    main(os.path.expanduser(sys.argv[1]), sys.argv[2].strip('/'),
         json.load(open(sys.argv[3], encoding='utf-8')) if len(sys.argv) > 3 else None)
