#!/usr/bin/env python3
"""
把一部按“ཡན་ལག / ལེའུ”分章的 Word 稿（.docx）拆成多篇经文 .md（texts/ 下），每章一篇。
用于“教史与史籍”等：一个豆腐块 = 一册，册内按章列出。

用法：python3 scripts/import_chapters.py <稿.docx> <texts 下的目录，如 chos-byung/mkhas-dga-stod> [书名（目录篇的大标题）]

约定（来自稿子本身）：
  · 开头“དཀར་ཆག”之后到第一个空行，是本册目录（每行一个 ཡན་ལག 或 ལེའུ）；
  · 正文里每章以与目录相同的标题行开头（个别标题折成两行，也能认出）；
  · 目录之后、第一个标题之前是扉页（书名、提要），连同目录一起放在第 00 篇“དཀར་ཆག”。
  · 一个 ཡན་ལག 下面紧接着 ལེའུ 时，二者合为一篇：ཡན་ལག 标题作小标题放在篇首。
  · 正文最后的结尾颂（印经题记）若目录里另列一行（如“པར་བྱང་སྨོན་ཚིག”），单独成篇。
段落：Word 的一段就是一段；连续的短偈句（每行以 “།” 结尾、不长）居中排成偈颂。
"""
import html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_texts import split_long, space_shad

HEAD = re.compile(r'^(ཡན་ལག|ལེའུ)་([^།]{1,12})།')


def clean(t):
    t = t.replace('\xa0', ' ').replace('\t', ' ')
    return re.sub(r' {2,}', ' ', t).strip()


def key(t):
    """只比“ཡན་ལག/ལེའུ + 序数”（目录与正文的拼法偶有出入，如 བཞི་བ / བཞི་པ、དང་བོ / དང་པོ）"""
    m = HEAD.match(re.sub(r'\s', '', t))
    return (m.group(1), m.group(2).replace('བོ', 'པོ').replace('བ', 'པ')) if m else None


def is_verse(t):
    return len(t) <= 70 and re.search(r'།\s*།?$', t) and t.count('།') <= 3 and not HEAD.match(t)


def render(paras):
    esc = lambda s: html.escape(s, quote=False)
    out, i = [], 0
    while i < len(paras):
        if is_verse(paras[i]):
            j = i
            while j < len(paras) and is_verse(paras[j]):
                j += 1
            if j - i >= 2:                      # 两行以上才当偈颂
                for k in range(i, j):
                    out.append(f'<p class="bo-verse{" last" if k == j - 1 else ""}">{esc(paras[k])}</p>')
                i = j
                continue
        for part in split_long(paras[i]):
            out.append(f'<p class="bo">{esc(part)}</p>')
        i += 1
    return out


def ordgen(h):
    """“ཡན་ལག་གཉིས་པ།” → “ཡན་ལག་གཉིས་པའི་”"""
    m = HEAD.match(h)
    return f'{m.group(1)}་{m.group(2)}འི་'


def main(src, prefix, book=''):
    import docx
    ps = [clean(p.text) for p in docx.Document(src).paragraphs]
    # 一行折成两段（前段以 tsheg 结尾）的，接回一段
    k = 0
    while k + 1 < len(ps):
        if ps[k].endswith('་') and ps[k + 1] and not HEAD.match(ps[k]):
            ps[k] += ps.pop(k + 1)
        else:
            k += 1
    i = next(k for k, t in enumerate(ps) if t == 'དཀར་ཆག')
    toc = []
    k = i + 1
    while k < len(ps) and ps[k] and ps[k] not in toc:      # 目录到空行为止；目录项重复出现，说明正文已开始
        toc.append(ps[k]); k += 1
    heads = [t for t in toc if HEAD.match(t)]          # 正文里要找的章题
    extra = [t for t in toc if not HEAD.match(t)]      # 如 པར་བྱང་སྨོན་ཚིག
    # 正文：找各章起点
    starts, ptr, k2 = [], 0, k
    while k2 < len(ps) and ptr < len(heads):
        t = ps[k2]
        if t and HEAD.match(t) and len(t) < 160:
            want = heads[ptr]
            if key(t) == key(want):
                # 标题折成两行：下一行是目录标题的后半
                nxt = ps[k2 + 1] if k2 + 1 < len(ps) else ''
                two = nxt and len(t) + 3 < len(want) and want.replace(' ', '').endswith(nxt.replace(' ', ''))
                starts.append((k2, 2 if two else 1, want)); ptr += 1
        k2 += 1
    if ptr < len(heads):
        raise SystemExit(f'没找全章题：缺 {heads[ptr:]}')
    front = [t for t in ps[k:starts[0][0]] if t]
    # 分篇
    arts = []
    j = 0
    while j < len(starts):
        pos, n, h = starts[j]
        sub = None
        if h.startswith('ཡན་ལག') and j + 1 < len(starts) and starts[j + 1][2].startswith('ལེའུ') \
                and not any(ps[pos + n:starts[j + 1][0]]):
            sub, j = h, j + 1
            pos, n, h = starts[j]
        end = starts[j + 1][0] if j + 1 < len(starts) else len(ps)
        body = [t for t in ps[pos + n:end] if t]
        arts.append([sub, h, body])
        j += 1
    # 结尾题记单独成篇：最后一篇里“……ཡན་ལག་…པའོ།། །།”之后的部分
    if extra and extra[-1] == 'པར་བྱང་སྨོན་ཚིག':
        last = arts[-1][2]
        cut = max((x for x, t in enumerate(last) if re.search(r'པའོ[།\s]*$', t) and 'ལེགས་པར་བཤད་པ' in t), default=None)
        if cut is not None and cut + 1 < len(last):
            arts.append([None, 'པར་བྱང་སྨོན་ཚིག', last[cut + 1:]])
            arts[-2][2] = last[:cut + 1]

    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'texts', prefix)
    os.makedirs(root, exist_ok=True)
    for f in os.listdir(root):
        if f.endswith('.md'):
            os.remove(os.path.join(root, f))
    esc = lambda s: html.escape(s, quote=False)

    # 00 目录：扉页 + 目录
    md = ['---', 'title: དཀར་ཆག', 'order: 0', '---', '']
    if book or front:
        md += [f'<h1 class="rz-t-title">{esc(book or front[0])}</h1>', '']
        md += render(front[1:] if not book else [t for t in front if t != book.split('།')[0] + '།']) + ['']
    md += ['<p class="rz-t-head">དཀར་ཆག</p>', '']
    for t in toc:
        md.append(f'<p class="bo-verse">{esc(t)}</p>')
    open(os.path.join(root, '00.md'), 'w', encoding='utf-8').write(space_shad('\n'.join(md) + '\n'))
    print('00  དཀར་ཆག')

    for n, (sub, h, body) in enumerate(arts, 1):
        title = (ordgen(sub) + h) if sub else h
        md = ['---', f'title: {title}', f'order: {n}', '---', '']
        if sub:
            md += [f'<p class="rz-t-author">{esc(sub)}</p>', '']
        md += [f'<h1 class="rz-t-title">{esc(h)}</h1>', '']
        md += render(body)
        open(os.path.join(root, f'{n:02d}.md'), 'w', encoding='utf-8').write(space_shad('\n'.join(md) + '\n'))
        print(f'{n:02d}  {len(body):4} 段  {title}')


if __name__ == '__main__':
    main(os.path.expanduser(sys.argv[1]), sys.argv[2].strip('/'), sys.argv[3] if len(sys.argv) > 3 else '')
