#!/usr/bin/env python3
"""
根敦群培《白史》（དེབ་ཐེར་དཀར་པོ།）：从佛陀法藏的藏汉对照稿（docs/综合/根敦群培白史01–03.md）只取藏文，
合成一篇，放在教史与史籍 chos-byung/deb-dkar。
用法：python3 scripts/import_deb_dkar.py <佛陀法藏仓库路径>
藏文段落原样保留（不改字）；稿中的原书页码 ༼N༽ 显示为页码标记；段内的换行接成一段。
"""
import html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_texts import space_shad
from import_chapters import render

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
TITLE = 'དེབ་ཐེར་དཀར་པོ། དགེ་འདུན་ཆོས་འཕེལ།'


def tibetan_blocks(path):
    s = open(path, encoding='utf-8').read()
    s = re.sub(r'^---\n.*?\n---\n', '', s, flags=re.S)
    for b in re.split(r'\n\s*\n', s):
        bo = len(re.findall(r'[ༀ-࿿]', b))
        han = len(re.findall(r'[一-鿿]', b))
        if bo > 5 and bo > han * 2:
            lines = [x.strip() for x in b.split('\n') if x.strip()]
            t = ''
            for x in lines:
                t += x if (not t or t.endswith('་')) else ' ' + x
            yield re.sub(r' {2,}', ' ', t)


def main(dt):
    paras = []
    for n in (1, 2, 3):
        paras += list(tibetan_blocks(os.path.join(dt, 'docs', '综合', f'根敦群培白史0{n}.md')))
    body = render(paras)
    body = [re.sub(r'༼([༠-༩]+)༽', r'<span class="rz-pg">\1</span>', x) for x in body]
    root = os.path.join(ROOT, 'texts', 'chos-byung', 'deb-dkar')
    os.makedirs(root, exist_ok=True)
    md = ['---', f'title: {TITLE}', 'order: 1', '---', '', f'<h1 class="rz-t-title">{html.escape(TITLE, quote=False)}</h1>', ''] + body
    open(os.path.join(root, '01.md'), 'w', encoding='utf-8').write(space_shad('\n'.join(md) + '\n'))
    d = os.path.join(ROOT, 'chos-byung', 'deb-dkar')
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.md'), 'w', encoding='utf-8').write('\n'.join([
        '---', 'layout: page', f'title: {TITLE}',
        '# 根敦群培《白史》藏文（scripts/import_deb_dkar.py 从佛陀法藏的藏汉对照稿取出藏文）',
        'search: false', 'catalog:', '  style: list', '  texts: chos-byung/deb-dkar', '---', '', '<Catalog />', '']))
    print(len(paras), '段', sum(len(p) for p in paras), '字')


if __name__ == '__main__':
    main(os.path.expanduser(sys.argv[1]))
