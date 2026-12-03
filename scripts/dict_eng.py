#!/usr/bin/env python3
"""
把 Dharmamitra 的 MITRA Tibetan Lexicon（StarDict，2026.11）转成 R2 上的分片 JSON，只取英文部分。
由 .github/workflows/dict.yml 运行。分片方式、规范化与 scripts/dict.py（藏→汉）完全相同。

用法：python3 scripts/dict_eng.py <解压后的目录> <输出目录> [样本目录]
输出（R2：dict/tib-eng/）：
  e/<n>.json  { 藏文词头: {"w": 藏文, "y": 威利, "s": [义项…]}, 别名: "=藏文词头" }
      义项 = [释义HTML, [英译…（按常用程度排列，不带次数）], 附注HTML, [[藏文例句HTML, 英文例句HTML, 出处, 链接] …]]
  meta.json
"""
import html, json, os, re, sys, glob, gzip
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dict import fnv, norm, read_ifo, read_idx, read_syn, decode_def, is_tib, SHARDS

MAX_EX = 3          # 每个义项最多几条英文例句

R_HEAD = re.compile(r'<div class="mitra-llm"><div style="font-size:1\.3em"><b>(.*?)</b> &nbsp; (.*?)</div>')
R_SENSE = re.compile(r'<div style="margin-top:\.7em"><b>\d+\. (.*?)</b></div>', re.S)
R_EN = re.compile(r'<li><b>English:</b> (.*?)</li>', re.S)
R_NOTE = re.compile(r'<li><b>Note:</b> (.*?)</li>', re.S)
R_EXBOX = re.compile(r'<div style="margin:\.35em 0 \.35em 1\.1em;padding-left:\.5em;border-left:2px solid #bbb">(.*?)</small></div>', re.S)
HL = re.compile(r'<b style="color:#a3000b">')


def keep(t, tags=('b', 'i')):
    """只留 <b> <i>，其余标签去掉"""
    t = HL.sub('<b>', t)
    return re.sub(r'<(?!/?(?:%s)>)[^>]*>' % '|'.join(tags), '', t).strip()


def renderings(s):
    s = re.sub(r'\s*·\s*\d+%.*$', '', s)                  # 去掉“· 93% of 21990”
    out = []
    for x in s.split(','):
        x = re.sub(r'\s*\(\d[\d,]*\)\s*$', '', x).strip()  # 去掉次数
        x = html.unescape(re.sub(r'<[^>]+>', '', x))
        if x and x not in out:
            out.append(x)
    return out


def examples(chunk):
    """义项下“Evidence”里 English 一组的例句"""
    k = chunk.find('<div><i>English:</i></div>')
    if k < 0:
        return []
    rest = chunk[k + len('<div><i>English:</i></div>'):]
    m = re.search(r'<div><i>[A-Za-z]+:</i></div>', rest)
    if m:
        rest = rest[:m.start()]
    out = []
    for box in R_EXBOX.findall(rest):
        parts = box.split('<br>')
        if len(parts) < 4:
            continue
        bo = re.sub(r'^<b>\d+\.</b>\s*', '', parts[0])
        en = re.sub(r'^en:\s*', '', parts[2])
        src = parts[3]
        a = re.search(r'<a href="(https://[^"]+)">(.*?)</a>', src)
        tr = re.search(r'—\s*<i>(.*?)</i>', src)
        title = html.unescape(re.sub(r'<[^>]+>', '', tr.group(1))) if tr else ''
        out.append([keep(bo), keep(en), title, a.group(1) if a else ''])
        if len(out) >= MAX_EX:
            break
    return out


def parse(h):
    m = R_HEAD.match(h)
    if not m:
        return None
    heads = list(R_SENSE.finditer(h))
    senses = []
    for i, s in enumerate(heads):
        chunk = h[s.end(): heads[i + 1].start() if i + 1 < len(heads) else len(h)]
        ul = re.search(r'<ul[^>]*>(.*?)</ul>', chunk, re.S)
        ul = ul.group(1) if ul else ''
        en = R_EN.search(ul)
        note = R_NOTE.search(ul)
        senses.append([keep(s.group(1), ('i',)), renderings(en.group(1)) if en else [],
                       keep(note.group(1), ('i',)) if note else '', examples(chunk)])
    if not senses:
        return None
    return {'w': html.unescape(m.group(1)), 'y': html.unescape(m.group(2)), 's': senses}


def main():
    src, out = sys.argv[1], sys.argv[2]
    sample = sys.argv[3] if len(sys.argv) > 3 else None
    ifo = glob.glob(os.path.join(src, '**', '*.ifo'), recursive=True)[0]
    base = ifo[:-4]
    info = read_ifo(ifo)
    seq = info.get('sametypesequence', '')
    entries = read_idx(base + '.idx' if os.path.exists(base + '.idx') else base + '.idx.gz',
                       int(info.get('idxoffsetbits', '32')))
    syns = read_syn(base + '.syn')
    dictp = base + '.dict.dz' if os.path.exists(base + '.dict.dz') else base + '.dict'
    blob = gzip.open(dictp).read() if dictp.endswith('.dz') else open(dictp, 'rb').read()
    print(f'entries={len(entries)} syn={len(syns)} dict={len(blob)}')

    shards = [dict() for _ in range(SHARDS)]
    keys = [None] * len(entries)
    bad = 0
    samples = {}
    for i, (wy, off, size) in enumerate(entries):
        d = parse(decode_def(blob[off:off + size], seq))
        if d is None:
            bad += 1
            continue
        k = norm(d['w'])
        keys[i] = k
        sh = shards[fnv(k) % SHARDS]
        if isinstance(sh.get(k), dict):           # 同一藏文两个词头：义项合并
            sh[k]['s'] += d['s']
        else:
            sh[k] = d
        if wy in ('sems can', 'ye shes', 'stong pa nyid', "'dod rten"):
            samples[wy] = d
    aliases = 0
    for i, (wy, _, _) in enumerate(entries):
        pass
    def alias(a, k):
        nonlocal aliases
        if a and k and a != k:
            sh = shards[fnv(a) % SHARDS]
            if a not in sh:
                sh[a] = '=' + k
                aliases += 1
    for i, (wy, _, _) in enumerate(entries):
        alias(wy.strip(), keys[i])
    for w, i in syns:
        alias(norm(w) if is_tib(w) else w.strip(), keys[i])

    os.makedirs(os.path.join(out, 'e'), exist_ok=True)
    for n, sh in enumerate(shards):
        if sh:
            with open(os.path.join(out, 'e', f'{n}.json'), 'w', encoding='utf-8') as f:
                json.dump(sh, f, ensure_ascii=False, separators=(',', ':'))
    meta = {'shards': SHARDS, 'count': len(entries), 'parsed': len(entries) - bad, 'aliases': aliases,
            'source': info.get('bookname', ''), 'date': info.get('date', '')}
    json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), ensure_ascii=False)
    print(meta)
    if sample:
        os.makedirs(sample, exist_ok=True)
        json.dump({'meta': meta, 'samples': samples}, open(os.path.join(sample, 'eng.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
