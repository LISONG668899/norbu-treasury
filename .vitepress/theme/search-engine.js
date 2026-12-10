// ============================================================
// 全文检索（浏览器端）：索引由 scripts/search-index.mjs 生成、存放在 R2 的 search/ 下，经 /api/sidx/… 取来。
// 每次搜索只取用得着的几个小分片（几十 KB），取过的留在内存里，同一次浏览不再重取。
// 切分规则必须与 scripts/search-index.mjs 完全一致（改动时两边一起改）。
//   · 输入里的垂符、空格把关键词分成几个词组：每个词组都要出现（与），总次数 = 各词组次数之和
//   · 一个音节：查单音节表；两个音节：查相邻两音节表；三个以上：先用两音节表找出候选文章，
//     再用位置表逐处核对是否真的连在一起，所以次数是准确的
// ============================================================

export const U_SHARDS = 1024
export const B_SHARDS = 4096
export function fnv(s) {
  let h = 0x811c9dc5
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) }
  return h >>> 0
}
const uShard = (ha) => ha % U_SHARDS
const bShard = (ha, hb) => ((Math.imul(ha, 0x9e3779b1) ^ hb) >>> 0) % B_SHARDS

const SYL = /[ཀ-ྼ]+/g
const JOIN = /^[\s་༌]*[་༌][\s་༌]*$/
/** 关键词 → 词组数组（每个词组是音节数组） */
export function phrasesOf(q) {
  q = String(q || '').normalize('NFD')
  const out = []
  let cur = [], last = -1
  for (const m of q.matchAll(SYL)) {
    const joined = last >= 0 && JOIN.test(q.slice(last, m.index))
    if (!joined && cur.length) { out.push(cur); cur = [] }
    cur.push(m[0])
    last = m.index + m[0].length
  }
  if (cur.length) out.push(cur)
  // 同一个词组重复输入只算一次
  const seen = new Set()
  return out.filter((p) => { const k = p.join('་'); if (seen.has(k)) return false; seen.add(k); return true })
}

// ---------- 取文件 ----------
let base = '/api/sidx/'
let fetcher = async (path) => {
  const r = await fetch(base + path)
  if (r.status === 404) return null
  if (!r.ok) throw new Error('search ' + r.status)
  return path.endsWith('.json') ? r.json() : new Uint8Array(await r.arrayBuffer())
}
/** 测试用：换成读本机文件 */
export function setFetcher(f) { fetcher = f }

const cache = new Map()
function get(path) {
  if (!cache.has(path)) cache.set(path, fetcher(path).catch((e) => { cache.delete(path); throw e }))
  return cache.get(path)
}
export const loadDocs = () => get('docs.json')

// ---------- 读分片 ----------
const dec = new TextDecoder()
function varint(b, o) {
  let x = 0, m = 1, c
  do { c = b[o.i++]; x += (c & 127) * m; m *= 128 } while (c & 128)
  return x
}
/** 在分片里找某个键：返回 { n: 文章数, body: Uint8Array } 或 null */
function findEntry(buf, key) {
  if (!buf) return null
  const o = { i: 0 }
  const cnt = varint(buf, o)
  for (let e = 0; e < cnt; e++) {
    const kl = varint(buf, o)
    const k = dec.decode(buf.subarray(o.i, o.i + kl)); o.i += kl
    const n = varint(buf, o)
    const bl = varint(buf, o)
    if (k === key) return { n, body: buf.subarray(o.i, o.i + bl) }
    o.i += bl
  }
  return null
}
/** 文章与次数：Map 文章编号 → 次数 */
function readCounts(entry) {
  const m = new Map()
  if (!entry) return m
  const o = { i: 0 }
  let d = 0
  for (let j = 0; j < entry.n; j++) { d += varint(entry.body, o); m.set(d, varint(entry.body, o)) }
  return m
}
/** 位置：Map 文章编号 → 位置数组（需要对应的次数表来知道每篇有几个） */
function readPositions(entry, counts) {
  const m = new Map()
  if (!entry) return m
  const o = { i: 0 }
  for (const [d, k] of counts) {
    const a = new Array(k)
    let p = 0
    for (let j = 0; j < k; j++) { p += varint(entry.body, o); a[j] = p }
    m.set(d, a)
  }
  return m
}

async function uni(s) {
  const buf = await get(`u/${uShard(fnv(s))}.bin`)
  return readCounts(findEntry(buf, s))
}
async function bi(a, b, withPos) {
  const n = bShard(fnv(a), fnv(b))
  const key = a + '་' + b
  const counts = readCounts(findEntry(await get(`c/${n}.bin`), key))
  if (!withPos) return { counts }
  const pos = counts.size ? readPositions(findEntry(await get(`p/${n}.bin`), key), counts) : new Map()
  return { counts, pos }
}

/** 一个词组 → Map 文章编号 → 次数（准确） */
async function phraseCounts(p) {
  if (p.length === 1) return uni(p[0])
  if (p.length === 2) return (await bi(p[0], p[1], false)).counts
  // 三个音节以上：先用各相邻两音节的次数表求交集，再按位置核对
  const pairs = []
  for (let i = 0; i + 1 < p.length; i++) pairs.push([p[i], p[i + 1]])
  const cs = await Promise.all(pairs.map(([a, b]) => bi(a, b, false)))
  let cand = [...cs[0].counts.keys()]
  for (const c of cs.slice(1)) cand = cand.filter((d) => c.counts.has(d))
  const out = new Map()
  if (!cand.length) return out
  const ps = await Promise.all(pairs.map(([a, b]) => bi(a, b, true)))
  for (const d of cand) {
    const sets = ps.map((x) => x.pos.get(d))
    const rest = sets.slice(1).map((a) => new Set(a))
    let k = 0
    for (const x of sets[0]) if (rest.every((s, j) => s.has(x + j + 1))) k++
    if (k) out.set(d, k)
  }
  return out
}

/**
 * 搜索：返回 { phrases, hits: [{ id, n }]（按次数从多到少）, total }
 * inScope(id)：可选，限定范围
 */
export async function searchAll(q, inScope) {
  const phrases = phrasesOf(q)
  if (!phrases.length) return { phrases, hits: [], total: 0 }
  const maps = await Promise.all(phrases.map(phraseCounts))
  maps.sort((a, b) => a.size - b.size)
  const hits = []
  let total = 0
  for (const [id, n0] of maps[0]) {
    if (inScope && !inScope(id)) continue
    let n = n0, ok = true
    for (const m of maps.slice(1)) { const k = m.get(id); if (!k) { ok = false; break } n += k }
    if (!ok) continue
    hits.push({ id, n })
    total += n
  }
  hits.sort((a, b) => b.n - a.n || a.id - b.id)
  return { phrases, hits, total }
}

// ---------- 阅读页的关键词底色 ----------
const reEsc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
/** 词组 → 在正文里找它的正则（音节之间只隔音节点，前后不能紧接别的藏文字母） */
export function phraseRegex(phrases) {
  if (!phrases.length) return null
  const alts = phrases
    .slice().sort((a, b) => b.join('').length - a.join('').length)
    .map((p) => p.map(reEsc).join('[\\s\\u0F0B\\u0F0C]*[\\u0F0B\\u0F0C][\\s\\u0F0B\\u0F0C]*'))
  return new RegExp(`(?<![\\u0F40-\\u0FBC])(?:${alts.join('|')})(?![\\u0F40-\\u0FBC])`, 'g')
}
/** 给容器里的文字加底色，返回加上的 <mark> 数组 */
export function highlight(root, q) {
  const re = phraseRegex(phrasesOf(q))
  if (!re || !root) return []
  const marks = []
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => (n.parentElement && n.parentElement.closest('.rz-pg, .rz-folio, mark') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT)
  })
  const nodes = []
  while (walker.nextNode()) nodes.push(walker.currentNode)
  for (const node of nodes) {
    const text = node.nodeValue.normalize('NFD')
    re.lastIndex = 0
    if (!re.test(text)) continue
    re.lastIndex = 0
    const frag = document.createDocumentFragment()
    let at = 0
    for (const m of text.matchAll(re)) {
      if (m.index > at) frag.append(text.slice(at, m.index))
      const mk = document.createElement('mark')
      mk.className = 'pk-hl'
      mk.textContent = m[0]
      frag.append(mk)
      marks.push(mk)
      at = m.index + m[0].length
    }
    if (at < text.length) frag.append(text.slice(at))
    node.parentNode.replaceChild(frag, node)
  }
  return marks
}
