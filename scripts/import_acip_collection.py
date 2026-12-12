#!/usr/bin/env python3
# ============================================================
# 把 ACIP（亚洲经典输入计划）Sungbum 压缩包里某段编号的录入本转成 texts/ 里的 .md，只收藏文。
# ACIP 是人工录入的拉丁转写（比 OCR 可靠），用 pyewts 的 ACIP→EWTS→Unicode 转成藏文。
# 同一编号在压缩包里会因分类重复出现，只取一份；按 ACIP 的主题分类分组（每组一“函”目录页）。
#
# 用法：python3 scripts/import_acip_collection.py <SUNGBUM.zip> <起编号> <止编号> <网址前缀> <文集藏文名>
#   或按作者（路径或文件名里的 ACIP 作者名）：起编号写 author:作者名，止编号写 0
#   例：python3 scripts/import_acip_collection.py SUNGBUM.zip 'author:SE RA RJE BTZUN' 0 gsung-bum/sera-jetsun 'སེ་ར་རྗེ་བཙུན་པའི་གསུང་འབུམ།'
#   例：python3 scripts/import_acip_collection.py SUNGBUM.zip 5260 5427 gsung-bum/tsongkhapa 'རྗེ་ཙོང་ཁ་པའི་གསུང་འབུམ།'
# 需要：pip install pyewts
# ============================================================
import os, re, sys, zipfile, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_dt_collection import write_text, fix_title, ROOT
from acip_conv import acip_to_bo, wylie_title

ORDER = ['RNAM THAR', 'BSTOD PA', 'LAM RIM', 'DBU MA', 'PHAR PHYIN', 'TSAD MA', 'DRANG NGES', "'DUL BA",
         'RGYUD', 'NYAMS LEN', 'CHO GA', "'PHRIN YIG", 'DRI LAN']


def code_key(c):
    m = re.match(r'S0?(\d+)(.*)', c)
    return (int(m.group(1)), m.group(2))


def main(zpath, lo, hi, prefix, title):
    z = zipfile.ZipFile(zpath)
    files, cats = {}, collections.defaultdict(collections.Counter)
    for i in z.infolist():
        if i.is_dir(): continue
        m = re.search(r'/(S0?(\d{4,5})[A-Z0-9\-]*)_(.*)', i.filename)
        if not m: continue
        if isinstance(lo, str):
            if lo not in i.filename.upper(): continue
        elif not lo <= int(m.group(2)) <= hi: continue
        files.setdefault(m.group(1), i)
        cats[m.group(1)][i.filename.split('/')[1].split('_')[0]] += 1
    groups = collections.defaultdict(list)
    for c in files:
        top = max(cats[c], key=cats[c].get)
        groups[top if top in ORDER else 'PHRAN TSEGS'].append(c)
    names = [g for g in ORDER + ['PHRAN TSEGS'] if g in groups]
    vols = []
    titles = collections.Counter(); seen = collections.Counter()
    for c, i in files.items():
        f = i.filename.split('/')[-1]
        titles[fix_title(wylie_title(f.split('_')[1] if '_' in f else c))] += 1
    for v, g in enumerate(names, 1):
        for n, c in enumerate(sorted(groups[g], key=code_key), 1):
            i = files[c]
            body = acip_to_bo(z.read(i).decode('latin1'))
            body = re.sub(r'[^ༀ-࿿\s]+', '', body)
            t = i.filename.split('/')[-1].split('_')[1] if '_' in i.filename.split('/')[-1] else c
            tt = fix_title(wylie_title(t))
            if titles[tt] > 1:
                seen[tt] += 1; tt += '༼' + str(seen[tt]).translate(str.maketrans('0123456789', '༠༡༢༣༤༥༦༧༨༩')) + '༽'
            write_text(os.path.join(ROOT, 'texts', prefix, f'v{v:02d}', f'{n:03d}.md'), tt, n, body)
        vols.append((v, wylie_title(g), len(groups[g])))
    base = os.path.join(ROOT, prefix); os.makedirs(base, exist_ok=True)
    items = ''.join(f'    - title: {t}\n      link: /{prefix}/v{v:02d}/\n' for v, t, _ in vols)
    open(os.path.join(base, 'index.md'), 'w', encoding='utf-8').write(
        f'---\nlayout: page\ntitle: {title}\n# ACIP 录入本（{lo if isinstance(lo, str) else f"S{lo}–S{hi}"}），scripts/import_acip_collection.py 导入，按 ACIP 主题分组，只收藏文\n'
        f'search: false\ncatalog:\n  style: shrine\n  items:\n{items}---\n\n<Catalog />\n')
    for v, t, n in vols:
        d = os.path.join(base, f'v{v:02d}'); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.md'), 'w', encoding='utf-8').write(
            f'---\nlayout: page\ntitle: {t}\n# {n} 篇：清单存放在 R2，来自 texts/{prefix}/v{v:02d}/\n'
            f'search: false\ncatalog:\n  style: list\n  texts: {prefix}/v{v:02d}\n---\n\n<Catalog />\n')
    print(prefix, sum(n for *_, n in vols), '篇', len(vols), '组')


if __name__ == '__main__':
    a = sys.argv[2]
    main(sys.argv[1], a[7:] if a.startswith('author:') else int(a), int(sys.argv[3]), sys.argv[4].strip('/'), sys.argv[5])
