# ============================================================
# TibetDoc（.dct，却嘉体编码）→ Unicode 藏文 Word 文档（Microsoft Himalaya 喜马拉雅字体）
# ------------------------------------------------------------
# 用法：python3 scripts/dct_to_himalaya.py <输出.zip> <压缩包1.rar|.zip> [压缩包2 …]
# 直接写进 zip（藏文长文件名超过 Linux 文件名长度限制）；超过 440MB 自动分成 _1、_2 … 几个包
# 压缩包里的文件夹结构、文件名照旧；每个 .dct 换成同名 .docx；.docx/.doc/.rtf 转成 .docx 并把全部文字改成喜马拉雅字体；
# 其他文件（.pdf、.pages 等）原样带上；.lnk 快捷方式、.exe、.savebk 备份不要。
# 解码用 import_pktc.py；文字一字不改。居中行仍居中，小字（注释）用小一号字，页码 ༼N༽ 照原样保留。
# ============================================================
import io, os, re, subprocess, sys, tempfile, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_pktc as P
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt

FONT = 'Microsoft Himalaya'
BIG, SMALL_PT = Pt(20), Pt(15)

def set_font(run, size):
    run.font.name = FONT
    run.font.size = size
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn('w:rFonts'))
    for k in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        rf.set(qn(k), FONT)
    szcs = rpr.find(qn('w:szCs'))
    if szcs is None:
        szcs = rpr.makeelement(qn('w:szCs'), {}); rpr.append(szcs)
    szcs.set(qn('w:val'), str(int(size.pt * 2)))

def dct_to_docx(data: bytes):
    tmp = os.path.join('/tmp', f'himalaya_tmp_{os.getpid()}.dct')
    open(tmp, 'wb').write(data)
    try:
        lines = [P.decode(l) for l in P.body(tmp)]
    finally:
        os.remove(tmp)
    doc = Document()
    st = doc.styles['Normal']
    st.font.name = FONT; st.font.size = BIG
    st.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:cs'), FONT)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
    small, cen = False, False
    for raw in '\n'.join(lines).split('\n'):
        is_c = cen or P.CENTER in raw
        cen ^= raw.count(P.CENTER) % 2 == 1
        raw = raw.replace(P.CENTER, '')
        if not raw.replace(P.SMALL, '').strip():
            small ^= raw.count(P.SMALL) % 2 == 1
            continue
        p = doc.add_paragraph()
        if is_c: p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for k, seg in enumerate(raw.split(P.SMALL)):
            if k: small = not small
            if seg:
                set_font(p.add_run(seg), SMALL_PT if small else BIG)
    bio = io.BytesIO(); doc.save(bio)
    return bio.getvalue()

def refont(data: bytes, ext):
    """Word/RTF 文档：文字不动，所有文字（含表格、页眉页脚）改用喜马拉雅字体"""
    if ext != 'docx':
        tmp = tempfile.mkdtemp()
        src = os.path.join(tmp, 'x.' + ext); open(src, 'wb').write(data)
        subprocess.run(['soffice', '--headless', '--convert-to', 'docx', '--outdir', tmp, src],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
        out = os.path.join(tmp, 'x.docx')
        if not os.path.exists(out): return None
        data = open(out, 'rb').read()
        subprocess.run(['rm', '-rf', tmp])
    doc = Document(io.BytesIO(data))
    root_parts = [doc.element] + [s.footer._element for s in doc.sections] + [s.header._element for s in doc.sections]
    for el in root_parts + [doc.styles.element]:
        for rpr in el.iter(qn('w:rPr')):
            rf = rpr.find(qn('w:rFonts'))
            if rf is None:
                rf = rpr.makeelement(qn('w:rFonts'), {}); rpr.insert(0, rf)
            for k in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
                rf.set(qn(k), FONT)
            for k in ('w:asciiTheme', 'w:hAnsiTheme', 'w:eastAsiaTheme', 'w:cstheme'):
                rf.attrib.pop(qn(k), None)
        for r in el.iter(qn('w:r')):
            if r.find(qn('w:rPr')) is None:
                rpr = r.makeelement(qn('w:rPr'), {}); r.insert(0, rpr)
                rf = rpr.makeelement(qn('w:rFonts'), {}); rpr.append(rf)
                for k in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
                    rf.set(qn(k), FONT)
    st = doc.styles['Normal'].font; st.name = FONT
    bio = io.BytesIO(); doc.save(bio)
    return bio.getvalue()

def entries(src):
    if src.lower().endswith('.rar'):
        from unrar.cffi import rarfile
        rf = rarfile.RarFile(src)
        for info in rf.infolist():
            if not info.is_dir():
                yield info.filename, (lambda i=info: rf.read(i))
    else:
        zf = zipfile.ZipFile(src)
        for info in zf.infolist():
            if info.is_dir(): continue
            n = info.filename
            if not info.flag_bits & 0x800:
                try: n = n.encode('cp437').decode('utf-8')
                except UnicodeError: pass
            yield n, (lambda i=info: zf.read(i))

LIMIT = 440 * 1024 * 1024

def main(out, srcs):
    n = m = r = 0
    part, zf, size = 0, None, 0
    stem = out[:-4] if out.lower().endswith('.zip') else out
    def open_part():
        nonlocal part, zf, size
        if zf: zf.close()
        part += 1; size = 0
        zf = zipfile.ZipFile(f'{stem}_{part}.zip', 'w', zipfile.ZIP_DEFLATED)
    open_part()
    for src in srcs:
        for name, read in entries(src):
            base = os.path.basename(name)
            if '__MACOSX' in name or re.search(r'\.(lnk|exe|savebk)$', name, re.I) or base.startswith('~$') or base == '.DS_Store' or base.startswith('._'): continue
            if name.lower().endswith('.dct'):
                data = dct_to_docx(read()); name = re.sub(r'\.dct$', '.docx', name, flags=re.I); n += 1
            elif re.search(r'\.(docx|doc|rtf)$', name, re.I) and not base.startswith('~$'):
                ext = name.rsplit('.', 1)[1].lower()
                new = refont(read(), ext)
                if new: data = new; name = name[:-len(ext)] + 'docx'; r += 1
                else: data = read(); m += 1
            else:
                data = read(); m += 1
            if size + len(data) > LIMIT: open_part()
            zf.writestr(name, data); size += len(data)
    zf.close()
    if part == 1: os.rename(f'{stem}_1.zip', f'{stem}.zip')
    print(f'转换 {n} 个 .dct，改字体 {r} 个 Word/RTF，原样带上 {m} 个其他文件，共 {part} 个包')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
