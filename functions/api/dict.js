// GET /api/dict?q=<藏文或威利转写>
//   → { q, w, y, zh: {r, x} | null, en: {s} | null, related }   或  { q, related, missing: true }
// 词典数据在 R2（由 GitHub Actions 生成）：
//   dict/tib-chn/  藏→汉对照词典（scripts/dict.py）：e/<n>.json 词条，p/<n>.json 首音节→相关词条
//   dict/tib-eng/  MITRA Tibetan Lexicon 的英文部分（scripts/dict_eng.py）：e/<n>.json 词条
// 两部词典的分片与规范化方式相同。来源：Dharmamitra（Nehrdich & Keutzer，CC BY-SA 4.0）
import { getJson, json } from './_r2.js'

const SHARDS = 4096
const PSHARDS = 1024

function fnv(s) {
  let h = 0x811c9dc5
  for (const b of new TextEncoder().encode(s)) {
    h ^= b
    h = Math.imul(h, 0x01000193) >>> 0
  }
  return h
}

const norm = (s) =>
  s.normalize('NFC').trim()
    .replace(/[\s་༌།༎༔]+$/u, '')
    .replace(/\s+/g, ' ')

const firstSyl = (s) => s.split(/[་༌།\s]+/u)[0]

async function lookup(env, base, k) {
  for (let hop = 0; hop < 2 && k; hop++) {
    const sh = await getJson(env, `${base}e/${fnv(k) % SHARDS}.json`)
    const v = sh && sh[k]
    if (!v) return null
    if (typeof v === 'string') { k = v.slice(1); continue }
    return { k, ...v }
  }
  return null
}

// 威利转写区分大小写（ta / Ta 不同）；照原样查不到时再试全小写
async function find(env, base, q) {
  return (await lookup(env, base, q)) || (/[A-Z]/.test(q) ? await lookup(env, base, q.toLowerCase()) : null)
}

async function related(env, k) {
  const fs = firstSyl(k)
  if (!fs) return []
  const sh = await getJson(env, `dict/tib-chn/p/${fnv(fs) % PSHARDS}.json`)
  return (sh && sh[fs]) || []
}

export async function onRequestGet({ request, env }) {
  const raw = (new URL(request.url).searchParams.get('q') || '').slice(0, 200)
  const q = norm(raw)
  if (!q) return json({ error: 'bad-request' }, 400)
  let [zh, en] = await Promise.all([find(env, 'dict/tib-chn/', q), find(env, 'dict/tib-eng/', q)])
  // 一部词典查到、另一部没查到时，用查到的藏文词头再查一次（两部词典收的别名不完全相同）
  if (zh && !en) en = await lookup(env, 'dict/tib-eng/', zh.k)
  if (en && !zh) zh = await lookup(env, 'dict/tib-chn/', en.k)
  const k = (zh || en || {}).k || q
  const rel = (await related(env, k)).filter((x) => norm(x) !== k).slice(0, 120)
  const cache = { 'cache-control': 'public, max-age=3600' }
  if (!zh && !en) return json({ q: raw, missing: true, related: rel }, 200, cache)
  const head = zh || en
  return json({
    q: raw, w: head.w, y: head.y || (en && en.y) || '',
    zh: zh ? (zh.h ? { h: zh.h } : { r: (zh.r || []).map((x) => x[0]), x: zh.x || [] }) : null,
    en: en ? { s: en.s } : null,
    related: rel
  }, 200, cache)
}
