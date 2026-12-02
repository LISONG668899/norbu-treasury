#!/usr/bin/env python3
"""
把 Dharmamitra 的藏→汉对照词典（StarDict 格式）转成 R2 上的分片 JSON。
由 .github/workflows/dict.yml 在 GitHub 上运行（下载、转换、上传都在那里做）。

用法：python3 scripts/dict.py <解压后的目录> <输出目录> [样本目录]

输出（上传到 R2 存储桶 lotustrove-texts 的 dict/tib-chn/ 下）：
  e/<n>.json   词条分片 { 规范化词形: {"w": 词头, "h": 释文HTML} 或 "=规范化词头"（别名，如威利转写）}
  p/<n>.json   前缀分片 { 首音节: [以它开头的词头, …] }，用于“相关词条”
  meta.json    { shards, pshards, count, source }
分片号 = FNV-1a 32 位（UTF-8 字节）对分片数取余；functions/api/dict.js 用同样的算法。
"""
import gzip, json, os, re, struct, sys, glob, unicodedata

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
    return s.lower()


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

    shards = [dict() for _ in range(SHARDS)]
    pref = [dict() for _ in range(PSHARDS)]
    heads = []
    for w, off, size in entries:
        h = decode_def(blob[off:off + size], seq)
        k = norm(w)
        heads.append(k)
        cur = shards[fnv(k) % SHARDS].get(k)
        if isinstance(cur, dict):          # 同一词头出现两次：合并释文
            cur['h'] += '\n' + h
        else:
            shards[fnv(k) % SHARDS][k] = {'w': w, 'h': h}
        fs = first_syllable(k)
        if fs and fs != k:
            pref[fnv(fs) % PSHARDS].setdefault(fs, []).append(w)
    aliases = 0
    for w, i in syns:
        a, k = norm(w), heads[i]
        if a and a != k:
            sh = shards[fnv(a) % SHARDS]
            if a not in sh:
                sh[a] = '=' + k
                aliases += 1

    os.makedirs(os.path.join(out, 'e'), exist_ok=True)
    os.makedirs(os.path.join(out, 'p'), exist_ok=True)
    for n, sh in enumerate(shards):
        if not sh:
            continue
        with open(os.path.join(out, 'e', f'{n}.json'), 'w', encoding='utf-8') as f:
            json.dump(sh, f, ensure_ascii=False, separators=(',', ':'))
    for n, sh in enumerate(pref):
        for fs in sh:
            sh[fs] = sorted(set(sh[fs]), key=lambda x: (len(x), x))[:PREFIX_CAP]
        if not sh:
            continue
        with open(os.path.join(out, 'p', f'{n}.json'), 'w', encoding='utf-8') as f:
            json.dump(sh, f, ensure_ascii=False, separators=(',', ':'))
    meta = {'shards': SHARDS, 'pshards': PSHARDS, 'count': len(entries), 'aliases': aliases,
            'source': info.get('bookname', ''), 'date': info.get('date', '')}
    with open(os.path.join(out, 'meta.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False)
    print(meta)

    if sample:   # 留一份样本，推到 dict-sample 分支，方便看条目的样子
        os.makedirs(sample, exist_ok=True)
        with open(os.path.join(sample, 'info.txt'), 'w', encoding='utf-8') as f:
            f.write(json.dumps(info, ensure_ascii=False, indent=1) + '\n')
            f.write(f'entries={len(entries)} syn={len(syns)} aliases={aliases}\n')
            f.write('syn sample:\n' + '\n'.join(f'{w}\t{entries[i][0]}' for w, i in syns[:60]) + '\n')
            f.write('files:\n' + '\n'.join(sorted(glob.glob(os.path.join(src, '**', '*'), recursive=True))) + '\n')
        picks = [0, 1, 2, 50, 500, 5000, 50000] + [i for i, (w, _, _) in enumerate(entries)
                                                   if norm(w) in ('སེམས་ཅན', 'བྱང་ཆུབ་སེམས་དཔའ', 'སྟོང་པ་ཉིད', 'ཡེ་ཤེས', 'རིག་པ')]
        with open(os.path.join(sample, 'entries.html'), 'w', encoding='utf-8') as f:
            for i in picks:
                if i < len(entries):
                    w, off, size = entries[i]
                    f.write(f'<!-- ===== {i} {w} ({size} bytes) ===== -->\n')
                    f.write(decode_def(blob[off:off + size], seq) + '\n\n')


if __name__ == '__main__':
    main()
