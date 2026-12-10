// ============================================================
// 全文检索索引（藏文按音节）：由 scripts/texts.mjs 生成经文时顺带建好，与经文一起上传到 R2 的 search/ 下。
// 读者搜索时，浏览器只取用得着的几个小分片（.vitepress/theme/search-engine.ts），服务器不做计算。
// ------------------------------------------------------------
// 切分规则（与浏览器端完全相同，改动时两边一起改）：
//   · 藏文音节 = 连续的藏文字母、元音、下加字等（U+0F40–U+0FBC），先做 Unicode NFD 规范化
//   · 两个音节之间只隔音节点（་ ༌，可夹空格）才算“相邻”；隔了垂符（།）、空格、其他符号就断开，
//     所以“…བྱང་ཆུབ། སེམས…”不会被当成“བྱང་ཆུབ་སེམས”
//   · 页码小标（rz-pg）、函页码（rz-folio）不算正文
// 索引文件（键名都在 search/ 下）：
//   docs.json        文章表 [[键名, 篇名] | 0, …]，下标就是文章编号（编号沿用上次的，删掉的位置记 0，新文章接在后面，
//                    这样一篇文章改动时，只有含它用字的分片会变，不必整套重传）
//   u/<n>.bin        单音节：音节 → 出现在哪些文章、各几次        （1024 片）
//   c/<n>.bin        相邻两个音节：→ 出现在哪些文章、各几次      （4096 片）
//   p/<n>.bin        相邻两个音节：在每篇文章里的位置（三个音节以上的词组靠它逐个核对是否真的连在一起）
//   meta.json        分片数、文章数等
// 分片格式（无符号变长整数 varint）：条目数；每条：键名字节数、键名(UTF-8)、文章数、正文字节数、正文
//   u/c 的正文：逐篇 [文章编号差值, 次数]；p 的正文：逐篇（顺序同 c）依次是各位置的差值（个数等于 c 里的次数）
// ============================================================

export const U_SHARDS = 1024
export const B_SHARDS = 4096

/** 32 位 FNV-1a（按 UTF-16 码元），浏览器端用同一个 */
export function fnv(s) {
  let h = 0x811c9dc5
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i)
    h = Math.imul(h, 0x01000193)
  }
  return h >>> 0
}
export const uShard = (ha) => ha % U_SHARDS
export const bShard = (ha, hb) => ((Math.imul(ha, 0x9e3779b1) ^ hb) >>> 0) % B_SHARDS

/** 正文 HTML → 去掉标签后的纯文字（页码、函页码不要） */
export function plain(html) {
  return html
    .replace(/<div class="rz-folio">[\s\S]*?<\/div>/g, ' ')
    .replace(/<span class="rz-pg">[\s\S]*?<\/span>/g, '')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&nbsp;/g, ' ')
}

const SYL = /[ཀ-ྼ]+/g
const JOIN = /^[\s་༌]*[་༌][\s་༌]*$/
/** 文字 → [音节, 是否与前一个相邻] */
export function* syllables(text) {
  text = text.normalize('NFD')
  let last = -1
  for (const m of text.matchAll(SYL)) {
    const joined = last >= 0 && JOIN.test(text.slice(last, m.index))
    yield [m[0], joined]
    last = m.index + m[0].length
  }
}

class Writer {
  constructor() { this.buf = Buffer.alloc(1 << 16); this.n = 0 }
  need(k) {
    if (this.n + k <= this.buf.length) return
    let len = this.buf.length * 2
    while (len < this.n + k) len *= 2
    const b = Buffer.alloc(len); this.buf.copy(b, 0, 0, this.n); this.buf = b
  }
  v(x) { this.need(10); while (x >= 128) { this.buf[this.n++] = (x % 128) | 128; x = Math.floor(x / 128) } this.buf[this.n++] = x }
  bytes(b) { this.need(b.length); b.copy(this.buf, this.n); this.n += b.length }
  out() { return this.buf.subarray(0, this.n) }
}

export class SearchIndex {
  /** prev：上次的 docs.json（数组），用来沿用文章编号 */
  constructor(prev) {
    this.docs = Array.isArray(prev) ? prev.map((d) => (Array.isArray(d) ? [d[0], d[1]] : 0)) : []
    this.idOf = new Map()
    this.docs.forEach((d, i) => d && this.idOf.set(d[0], i))
    this.seen = new Set()
    this.toks = []            // 文章编号 → Uint32Array（音节编号；0 = 断开）
    this.sylId = new Map()    // 音节 → 编号（从 1 起）
    this.syl = ['']
  }
  add(key, title, html) {
    let id = this.idOf.get(key)
    if (id === undefined) { id = this.docs.length; this.docs.push(0); this.idOf.set(key, id) }
    this.docs[id] = [key, title]
    this.seen.add(key)
    const arr = []
    for (const [s, joined] of syllables(plain(html))) {
      if (!joined && arr.length) arr.push(0)
      let n = this.sylId.get(s)
      if (n === undefined) { n = this.syl.length; this.sylId.set(s, n); this.syl.push(s) }
      arr.push(n)
    }
    this.toks[id] = Uint32Array.from(arr)
  }
  /** 逐个产出 [R2 键名, 内容] */
  *finish() {
    // 这次没有出现的文章（已删除）：位置记 0
    this.docs = this.docs.map((d) => (d && this.seen.has(d[0]) ? d : 0))
    const N = this.docs.length
    const hs = this.syl.map((s) => fnv(s))
    const keyBuf = this.syl.map((s) => Buffer.from(s, 'utf8'))
    const TSHEG = Buffer.from('་', 'utf8')

    // ---------- 单音节 ----------
    {
      const post = new Map()   // 音节编号 → [文章, 次数, 文章, 次数, …]
      for (let d = 0; d < N; d++) {
        const t = this.toks[d]
        if (!t || !this.docs[d]) continue
        const c = new Map()
        for (let i = 0; i < t.length; i++) if (t[i]) c.set(t[i], (c.get(t[i]) || 0) + 1)
        for (const [s, k] of c) {
          let a = post.get(s)
          if (!a) post.set(s, (a = []))
          a.push(d, k)
        }
      }
      const shards = Array.from({ length: U_SHARDS }, () => [])
      for (const s of post.keys()) shards[uShard(hs[s])].push(s)
      for (let n = 0; n < U_SHARDS; n++) {
        const w = new Writer()
        w.v(shards[n].length)
        for (const s of shards[n]) {
          const a = post.get(s)
          const body = new Writer()
          let prev = 0
          for (let i = 0; i < a.length; i += 2) { body.v(a[i] - prev); body.v(a[i + 1]); prev = a[i] }
          w.v(keyBuf[s].length); w.bytes(keyBuf[s]); w.v(a.length / 2)
          const b = body.out(); w.v(b.length); w.bytes(b)
        }
        yield [`search/u/${n}.bin`, Buffer.from(w.out())]
      }
    }

    // ---------- 相邻两音节：分 16 轮做，每轮只管 1/16 的分片，免得占用太多内存 ----------
    const ROUNDS = 16
    const S2 = 4194304   // 2^22：音节编号上限
    if (this.syl.length >= S2) throw new Error('音节种类太多')
    for (let r = 0; r < ROUNDS; r++) {
      const post = new Map()   // 键 a*S2+b → { d: [文章], c: [次数], p: [各篇位置数组] }
      for (let d = 0; d < N; d++) {
        const t = this.toks[d]
        if (!t || !this.docs[d]) continue
        const local = new Map()
        for (let i = 0; i + 1 < t.length; i++) {
          const a = t[i], b = t[i + 1]
          if (!a || !b) continue
          if (bShard(hs[a], hs[b]) % ROUNDS !== r) continue
          const k = a * S2 + b
          let p = local.get(k)
          if (!p) local.set(k, (p = []))
          p.push(i)
        }
        for (const [k, p] of local) {
          let e = post.get(k)
          if (!e) post.set(k, (e = { d: [], p: [] }))
          e.d.push(d); e.p.push(p)
        }
      }
      const shards = new Map()
      for (const k of post.keys()) {
        const a = Math.floor(k / S2), b = k % S2
        const n = bShard(hs[a], hs[b])
        if (!shards.has(n)) shards.set(n, [])
        shards.get(n).push(k)
      }
      for (let n = r; n < B_SHARDS; n += ROUNDS) {
        const keys = shards.get(n) || []
        const wc = new Writer(), wp = new Writer()
        wc.v(keys.length); wp.v(keys.length)
        for (const k of keys) {
          const a = Math.floor(k / S2), b = k % S2
          const kb = Buffer.concat([keyBuf[a], TSHEG, keyBuf[b]])
          const e = post.get(k)
          const bc = new Writer(), bp = new Writer()
          let prev = 0
          for (let j = 0; j < e.d.length; j++) {
            bc.v(e.d[j] - prev); bc.v(e.p[j].length); prev = e.d[j]
            let pp = 0
            for (const x of e.p[j]) { bp.v(x - pp); pp = x }
          }
          for (const [w, body] of [[wc, bc.out()], [wp, bp.out()]]) {
            w.v(kb.length); w.bytes(kb); w.v(e.d.length); w.v(body.length); w.bytes(body)
          }
        }
        yield [`search/c/${n}.bin`, Buffer.from(wc.out())]
        yield [`search/p/${n}.bin`, Buffer.from(wp.out())]
      }
    }
    yield ['search/docs.json', JSON.stringify(this.docs)]
    yield ['search/meta.json', JSON.stringify({ u: U_SHARDS, b: B_SHARDS, docs: N, syllables: this.syl.length - 1 })]
  }
}
