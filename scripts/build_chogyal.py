#!/usr/bin/env python3
"""
把 TibetDoc 的却嘉体（TibetanChogyal，TCC 旧编码，五个字体 Ticgn / Ticgs1–4）合成一个 Unicode 网页字体。
网页上的文字仍是标准 Unicode 藏文（复制、下载、搜索都不受影响），只是显示时用却嘉体的字形。

用法：python3 scripts/build_chogyal.py <放五个 .ttf 的目录> public/fonts/chogyal.woff2
做法：
  · 字形→Unicode 对照用 scripts/pktc_tm.json（TCC 编码与 Tibetan Machine 相同）
  · 单个字母、标点：cmap 直接对应
  · 叠字（如 རྐྱ、སྒྲ、梵文合体字）：GSUB 连字，把 Unicode 字母序列换成整个叠字字形
  · 元音、下加符号等：GPOS 标记定位——上方元音对齐字头水平中心；下方 ུ 等挂在字形最低处
  · 字形缩放、上移，使大小与基线跟原来的 Noto Serif Tibetan 一致
字体版权属 Tony Duff / Tibetan Computer Company；仅用于本站显示。
"""
import json, os, sys, unicodedata
from fontTools.ttLib import TTFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, 'pktc_tm.json'), encoding='utf-8'))
FILES = {'TIMN': 'Ticgn.ttf', 'TIMS1': 'Ticgs1.ttf', 'TIMS2': 'Ticgs2.ttf', 'TIMS3': 'Ticgs3.ttf', 'TIMS4': 'Ticgs4.ttf'}
UPM = 2048
K = 1150 / 1000 * UPM / 1139           # 却嘉体 ཀ 高 1139 → 与 Noto 的 ཀ（1.15em）一样高
HEAD = round(678 / 1000 * UPM)          # 字头（上缘）放在 Noto 的同一高度

def is_mark(s):
    return all(unicodedata.category(c) == 'Mn' for c in s)

def uname(c):
    return 'uni%04X' % ord(c)

def build(src, out):
    glyphs, adv, bounds = {}, {}, {}
    order = ['.notdef', 'space']
    pen = TTGlyphPen(None); glyphs['.notdef'] = pen.glyph(); adv['.notdef'] = 1000
    pen = TTGlyphPen(None); glyphs['space'] = pen.glyph(); adv['space'] = round(300 * K)
    best = {}                                   # Unicode 串 → 字形名
    for fi, (key, fn) in enumerate(FILES.items()):
        f = TTFont(os.path.join(src, fn)); cm = f['cmap'].getcmap(3, 1).cmap; gs = f.getGlyphSet()
        for code, s in sorted(T[key].items(), key=lambda x: int(x[0])):
            code = int(code)
            g = cm.get(0xF000 + code) or cm.get(code)
            if not g:
                try: g = cm.get(ord(bytes([code]).decode('cp1252')))
                except UnicodeDecodeError: g = None
            if not g or not s: continue
            name = f'c{fi}_{code}'
            p = TTGlyphPen(None)
            gs[g].draw(TransformPen(p, (K, 0, 0, K, 0, HEAD)))
            glyphs[name] = p.glyph(); order.append(name)
            mark = is_mark(s)
            adv[name] = 0 if mark else round(f['hmtx'][g][0] * K)
            b = BoundsPen(None); gs[g].draw(TransformPen(b, (K, 0, 0, K, 0, HEAD))); bounds[name] = b.bounds
            best.setdefault(s, []).append((key, code, name))
    # 每个 Unicode 串选一个字形：基本字取 TIMN 里编码最小的；下方 ུ 等选紧贴 ཀ 下缘的那一个
    ka_bottom = bounds[best['ཀ'][0][2]][1]
    choice = {}
    for s, lst in best.items():
        if s in ('ུ', 'ཱ', 'ཱུ', '྄'):
            lst = sorted(lst, key=lambda x: (x[0] != 'TIMN', abs(bounds[x[2]][3] - ka_bottom) if bounds[x[2]] else 9e9))
        else:
            lst = sorted(lst, key=lambda x: (x[0] != 'TIMN', x[1] >= 128, x[1]))
        choice[s] = lst[0][2]
    # cmap：单字
    cmap = {0x20: 'space', 0xA0: 'space'}
    for s, g in choice.items():
        if len(s) == 1: cmap[ord(s)] = g
    # 没有单独字形、但组合里会出现的字符：给一个空的占位字形，使连字能匹配
    need = sorted({c for s in choice for v in (s, unicodedata.normalize('NFD', s)) for c in v if ord(c) not in cmap})
    for c in need:
        name = uname(c); pen = TTGlyphPen(None); glyphs[name] = pen.glyph(); order.append(name)
        adv[name] = 0 if is_mark(c) else 0; bounds[name] = None; cmap[ord(c)] = name
    gname = lambda c: cmap[ord(c)]
    fea = ['languagesystem DFLT dflt;', 'languagesystem tibt dflt;']
    # 预组合字符拆开
    dec = {'ཱི': 'ཱི', 'ཱུ': 'ཱུ', 'ཱྀ': 'ཱྀ',
           'གྷ': 'གྷ', 'ཌྷ': 'ཌྷ', 'དྷ': 'དྷ', 'བྷ': 'བྷ',
           'ཛྷ': 'ཛྷ', 'ཀྵ': 'ཀྵ', 'ྒྷ': 'ྒྷ', 'ྜྷ': 'ྜྷ',
           'ྡྷ': 'ྡྷ', 'ྦྷ': 'ྦྷ', 'ྫྷ': 'ྫྷ', 'ྐྵ': 'ྐྵ'}
    dl = []
    for p, d in dec.items():
        if ord(p) in cmap and all(ord(c) in cmap for c in d) and p not in choice:
            dl.append(f'  sub {gname(p)} by {" ".join(gname(c) for c in d)};')
    if dl: fea += ['lookup decomp {'] + dl + ['} decomp;']
    # 连字：多字符串 → 字形（长的优先，由 feaLib 自动排序）
    ligs, seen = [], set()
    for s, g in choice.items():
        # 同一个字的几种 Unicode 写法（如 ཀྵ = U+0F69 或 U+0F40 U+0FB5；ཱུ = U+0F75 或 U+0F71 U+0F74）都接上
        for v in (s, unicodedata.normalize('NFD', s), unicodedata.normalize('NFC', s)):
            if len(v) > 1 and v not in seen and all(ord(c) in cmap for c in v):
                seen.add(v); ligs.append(f'  sub {" ".join(gname(c) for c in v)} by {g};')
    fea += ['lookup ligs {'] + ligs + ['} ligs;']
    fea += ['feature ccmp {'] + (['  lookup decomp;'] if dl else []) + ['  lookup ligs;', '} ccmp;']
    # 标记定位
    marks = {g for s, g in choice.items() if is_mark(s)} | {cmap[ord(c)] for c in need if is_mark(c)}
    bases = [g for s, g in choice.items() if not is_mark(s)]
    below = set()
    for s, g in choice.items():
        if is_mark(s) and bounds.get(g) and bounds[g][3] < HEAD * 0.6:
            below.add(g)
    above = marks - below
    def mk(g, lo):
        b = bounds.get(g)
        if not b: return (0, 0)
        return (round((b[0] + b[2]) / 2), round(b[3]) if lo else HEAD)
    lines = []
    for g in sorted(above):
        x, y = mk(g, False); lines.append(f'markClass {g} <anchor {x} {y}> @TOP;')
    for g in sorted(below):
        x, y = mk(g, True); lines.append(f'markClass {g} <anchor {x} {y}> @BOT;')
    pos = []
    for g in bases:
        b = bounds.get(g)
        if not b: continue
        cx = round((b[0] + b[2]) / 2)
        pos.append(f'  pos base {g} <anchor {cx} {HEAD}> mark @TOP <anchor {cx} {round(b[1])}> mark @BOT;')
    # 标记叠标记：下方标记下面再挂下方标记，上方标记上再加上方标记
    mm = []
    for g in sorted(below):
        b = bounds[g]; mm.append(f'  pos mark {g} <anchor {round((b[0]+b[2])/2)} {round(b[1])}> mark @BOT;')
    for g in sorted(above):
        b = bounds.get(g)
        if b: mm.append(f'  pos mark {g} <anchor {round((b[0]+b[2])/2)} {round(b[3])}> mark @TOP;')
    fea += lines + ['feature mark {'] + pos + ['} mark;', 'feature mkmk {'] + mm + ['} mkmk;']
    fea += ['table GDEF {', f'  GlyphClassDef [{" ".join(sorted(set(bases)))}], , [{" ".join(sorted(marks))}], ;', '} GDEF;']
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    metrics = {}
    for g in order:
        gl = glyphs[g]; gl.recalcBounds(fb.font['glyf']) if hasattr(gl, 'recalcBounds') else None
        metrics[g] = (adv[g], getattr(gl, 'xMin', 0) if gl.numberOfContours else 0)
    fb.setupHorizontalMetrics(metrics)
    asc, desc = round(1466 / 1000 * UPM), round(-1349 / 1000 * UPM)
    fb.setupHorizontalHeader(ascent=asc, descent=desc)
    fb.setupNameTable({'familyName': 'PK Chogyal', 'styleName': 'Regular',
                       'copyright': 'Glyphs from TibetanChogyal, copyright (c) 1995-2007 Tony Duff. Converted to Unicode for lotustrove.org display only.'})
    fb.setupOS2(sTypoAscender=asc, sTypoDescender=desc, sTypoLineGap=0, usWinAscent=asc, usWinDescent=-desc, fsType=0)
    fb.setupPost()
    addOpenTypeFeaturesFromString(fb.font, '\n'.join(fea))
    fb.font.flavor = 'woff2' if out.endswith('.woff2') else None
    fb.font.save(out)
    print('glyphs', len(order), 'ligatures', len(ligs), 'marks', len(marks), '→', out, os.path.getsize(out), 'bytes')

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
