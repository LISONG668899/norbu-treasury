#!/usr/bin/env python3
"""
把 Dharmamitra 的藏→汉对照词典（StarDict 格式）转成 R2 上的分片 JSON。
由 .github/workflows/dict.yml 在 GitHub 上运行（下载、转换、上传都在那里做）。

用法：python3 scripts/dict.py <解压后的目录> <输出目录> [样本目录]

输出（上传到 R2 存储桶 lotustrove-texts 的 dict/tib-chn/ 下）：
  e/<n>.json   词条分片 { 藏文词头(去掉末尾 tsheg): 词条（见 parse()）, 别名（威利、带 tsheg 等）: "=藏文词头" }
  p/<n>.json   前缀分片 { 首音节: [以它开头的词头, …] }，用于“相关词条”
  meta.json    { shards, pshards, count, source }
分片号 = FNV-1a 32 位（UTF-8 字节）对分片数取余；functions/api/dict.js 用同样的算法。
"""
import gzip, html, json, os, re, struct, sys, glob, unicodedata

SHARDS = 4096
PSHARDS = 1024
PREFIX_CAP = 300


def fnv(s: str) -> int:
    h = 0x811C9DC5
    for b in s.encode('utf-8'):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def norm(s: str) -> str:
    s = unicodedata.normalize('NFC', s).strip()
    s = re.sub(r'[\s་༌།༎༔]+$', '', s)   # 去掉末尾的 tsheg、shad、空格
    s = re.sub(r'\s+', ' ', s)
    return s


def first_syllable(s: str) -> str:
    return re.split(r'[་༌།\s]+', s, maxsplit=1)[0]


def read_ifo(path):
    info = {}
    with open(path, encoding='utf-8') as f:
        for line in f:
            if '=' in line:
                k, v = line.rstrip('\n').split('=', 1)
                info[k] = v
    return info


def read_idx(path, offbits=32):
    data = open(path, 'rb').read() if not path.endswith('.gz') else gzip.open(path).read()
    out, i, n = [], 0, len(data)
    fmt, step = ('>QI', 12) if offbits == 64 else ('>II', 8)
    while i < n:
        j = data.index(b'\0', i)
        w = data[i:j].decode('utf-8')
        off, size = struct.unpack(fmt, data[j + 1:j + 1 + step])
        out.append((w, off, size))
        i = j + 1 + step
    return out


def read_syn(path):
    if not path or not os.path.exists(path):
        return []
    data = open(path, 'rb').read()
    out, i, n = [], 0, len(data)
    while i < n:
        j = data.index(b'\0', i)
        w = data[i:j].decode('utf-8')
        (k,) = struct.unpack('>I', data[j + 1:j + 5])
        out.append((w, k))
        i = j + 5
    return out


def decode_def(raw: bytes, seq: str) -> str:
    # sametypesequence 只有一种类型时，数据就是该类型的内容本身
    if seq and len(seq) == 1:
        return raw.decode('utf-8', 'replace')
    # 否则每段以类型字母开头，小写类型以 \0 结束
    parts, i = [], 0
    while i < len(raw):
        t = chr(raw[i]); i += 1
        j = raw.find(b'\0', i)
        if j < 0:
            j = len(raw)
        parts.append(raw[i:j].decode('utf-8', 'replace'))
        i = j + 1
    return '\n'.join(parts)


HL = re.compile(r'<b style="color:#a3000b">')
R_HEAD = re.compile(r'<div class="mitra-pair"><div style="font-size:1\.3em"><b>(.*?)</b> &nbsp; (.*?)</div>')
R_STAT = re.compile(r'<div style="color:#666;margin:\.2em 0 \.6em">(.*?)</div>')
R_REND = re.compile(r'<li><b>(.*?)</b> <span style="color:#666">\(([\d,]+) · ([\d.]+)%\)</span></li>')
R_GRP = re.compile(r'<div style="margin:\.5em 0 \.2em">\d+\. <b>(.*?)</b></div>')
EX_SPLIT = '<div style="margin:.3em 0 .5em 1.1em;padding-left:.5em;border-left:2px solid #bbb">'
R_EX = re.compile(r'<div><span style="color:#666">Tibetan:</span> (.*?)</div>'
                  r'<div style="color:#666;font-size:\.9em;margin-left:1\.2em">(.*?)</div>'
                  r'<div><span style="color:#666">Chinese:</span> (.*?)</div>'
                  r'<div style="font-size:\.85em;color:#666">(.*?)</div>', re.S)
R_LINK = re.compile(r'<a href="([^"]+)"><i>(.*?)</i></a>')


def clean(t):
    """只留 <b>…</b>，其余标签一律去掉（页面用 v-html 显示）"""
    return re.sub(r'<(?!/?b>)[^>]*>', '', t)


def parse(h):
    """把一条释文 HTML 拆成结构化数据；拆不了返回 None（那就原样保存 HTML）。
    { w 藏文词头, y 威利, n [出现次数, 经数, 译法数], r [[汉译, 次数, 百分比]…],
      x [[汉译, [[藏文句, 威利句, 汉文句, [[藏文出处链接, 题名], [汉文出处链接, 题名]]] …]] …] }"""
    m = R_HEAD.match(h)
    st = R_STAT.search(h)
    if not m or not st:
        return None
    nums = [int(x.replace(',', '')) for x in re.findall(r'\d[\d,]*', st.group(1))]
    ol = re.search(r'<ol[^>]*>(.*?)</ol>', h, re.S)
    lis = re.findall(r'<li>.*?</li>', ol.group(1), re.S) if ol else []
    rend = [[html.unescape(a), int(c.replace(',', '')), float(p)] for a, c, p in R_REND.findall(ol.group(1))] if ol else []
    if len(rend) != len(lis):
        return None
    x = []
    k = h.find('<div><b>Examples</b></div>')
    if k >= 0:
        body = h[k:]
        heads = list(R_GRP.finditer(body))
        for gi, g in enumerate(heads):
            chunk = body[g.end(): heads[gi + 1].start() if gi + 1 < len(heads) else len(body)]
            parts = chunk.split(EX_SPLIT)[1:]
            exs = []
            for part in parts:
                e = R_EX.search(part)
                if not e:
                    return None
                bo, wy, zh = (clean(HL.sub('<b>', t)) for t in e.groups()[:3])
                exs.append([bo, wy, zh, [[u, clean(n)] for u, n in R_LINK.findall(e.group(4)) if u.startswith('https://')]])
            x.append([html.unescape(g.group(1)), exs])
        if not heads:
            return None
    return {'w': html.unescape(m.group(1)), 'y': html.unescape(m.group(2)), 'n': nums, 'r': rend, 'x': x}


def is_tib(s):
    return any('\u0F00' <= c <= '\u0FFF' for c in s)


def main():
    src, out = sys.argv[1], sys.argv[2]
    sample = sys.argv[3] if len(sys.argv) > 3 else None
    ifo = glob.glob(os.path.join(src, '**', '*.ifo'), recursive=True)
    assert ifo, '没找到 .ifo'
    base = ifo[0][:-4]
    info = read_ifo(ifo[0])
    seq = info.get('sametypesequence', '')
    idxp = base + '.idx' if os.path.exists(base + '.idx') else base + '.idx.gz'
    entries = read_idx(idxp, int(info.get('idxoffsetbits', '32')))
    syns = read_syn(base + '.syn')
    dictp = base + '.dict.dz' if os.path.exists(base + '.dict.dz') else base + '.dict'
    blob = gzip.open(dictp).read() if dictp.endswith('.dz') else open(dictp, 'rb').read()
    print(f'ifo={info} entries={len(entries)} syn={len(syns)} dict={len(blob)}')

    # 每条词头（威利）对应的藏文写法：取同义词表里第一个藏文形式
    tib_of = {}
    for w, i in syns:
        if is_tib(w) and i not in tib_of:
            tib_of[i] = w

    shards = [dict() for _ in range(SHARDS)]
    pref = [dict() for _ in range(PSHARDS)]
    keys = [None] * len(entries)
    raw_n = 0
    samples = {}
    for i, (wy, off, size) in enumerate(entries):
        h = decode_def(blob[off:off + size], seq)
        d = parse(h)
        if d is None:
            raw_n += 1
            tib = tib_of.get(i) or wy
            safe = re.sub(r'<(/?)(\w+)[^>]*>',
                          lambda m: f'<{m.group(1)}{m.group(2).lower()}>' if m.group(2).lower() in ('b', 'i', 'br', 'div', 'ol', 'ul', 'li', 'span') else '', h)
            d = {'w': norm(tib), 'y': wy, 'h': safe}
        k = norm(d['w'])
        keys[i] = k
        sh = shards[fnv(k) % SHARDS]
        old = sh.get(k)
        if isinstance(old, dict):       # 两个威利写法对应同一藏文：保留出现次数多的
            if (d.get('n') or [0])[0] <= (old.get('n') or [0])[0]:
                keys[i] = k
                continue
        sh[k] = d
        if wy in ('sems can', "byang chub sems dpa'", 'stong pa nyid', 'ye shes', 'rig pa', 'chos nyid') or i in (0, 5000):
            samples[wy] = (h, d)
        fs = first_syllable(k)
        if fs and fs != k:
            pref[fnv(fs) % PSHARDS].setdefault(fs, []).append((-(d.get('n') or [0])[0], len(k), d['w']))
    aliases = 0

    def alias(a, k):
        nonlocal aliases
        if a and a != k:
            sh = shards[fnv(a) % SHARDS]
            if a not in sh:
                sh[a] = '=' + k
                aliases += 1
    for i, (wy, _, _) in enumerate(entries):
        alias(wy.strip(), keys[i])
    for w, i in syns:
        alias(norm(w) if is_tib(w) else w.strip(), keys[i])

    os.makedirs(os.path.join(out, 'e'), exist_ok=True)
    os.makedirs(os.path.join(out, 'p'), exist_ok=True)
    for n, sh in enumerate(shards):
        if not sh:
            continue
        with open(os.path.join(out, 'e', f'{n}.json'), 'w', encoding='utf-8') as f:
            json.dump(sh, f, ensure_ascii=False, separators=(',', ':'))
    for n, sh in enumerate(pref):
        if not sh:
            continue
        for fs in sh:
            sh[fs] = [w for _, _, w in sorted(set(sh[fs]))[:PREFIX_CAP]]
        with open(os.path.join(out, 'p', f'{n}.json'), 'w', encoding='utf-8') as f:
            json.dump(sh, f, ensure_ascii=False, separators=(',', ':'))
    meta = {'shards': SHARDS, 'pshards': PSHARDS, 'count': len(entries), 'aliases': aliases, 'raw': raw_n,
            'source': info.get('bookname', ''), 'date': info.get('date', '')}
    with open(os.path.join(out, 'meta.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False)
    print(meta)

    if sample:   # 留一份样本，推到 dict-sample 分支，方便看条目的样子
        os.makedirs(sample, exist_ok=True)
        with open(os.path.join(sample, 'info.txt'), 'w', encoding='utf-8') as f:
            f.write(json.dumps(info, ensure_ascii=False, indent=1) + '\n')
            f.write(json.dumps(meta, ensure_ascii=False) + '\n')
            f.write('syn sample:\n' + '\n'.join(f'{w}\t{entries[i][0]}' for w, i in syns[:40]) + '\n')
        with open(os.path.join(sample, 'entries.html'), 'w', encoding='utf-8') as f:
            for wy, (h, d) in samples.items():
                f.write(f'<!-- ===== {wy} ({len(h)} bytes) ===== -->\n{h}\n\n')
        with open(os.path.join(sample, 'parsed.json'), 'w', encoding='utf-8') as f:
            json.dump({wy: d for wy, (h, d) in samples.items()}, f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
