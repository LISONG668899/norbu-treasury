// GET /api/dict?q=<藏文或威利转写>  →  { q, w, y, n, r, x（或 h）, related }  或  { q, related, missing: true }
// 词典数据在 R2：dict/tib-chn/e/<n>.json（词条分片）、p/<n>.json（首音节→相关词条），由 scripts/dict.py 生成。
// 来源：Dharmamitra 藏→汉对照词典（Nehrdich & Keutzer，CC BY-SA 4.0）
import { getJson, json } from './_r2.js'

const BASE = 'dict/tib-chn/'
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

async function lookup(env, k) {
  for (let hop = 0; hop < 2 && k; hop++) {
    const sh = await getJson(env, `${BASE}e/${fnv(k) % SHARDS}.json`)
    const v = sh && sh[k]
    if (!v) return null
    if (typeof v === 'string') { k = v.slice(1); continue }
    return { k, ...v }
  }
  return null
}

async function related(env, k) {
  const fs = firstSyl(k)
  if (!fs) return []
  const sh = await getJson(env, `${BASE}p/${fnv(fs) % PSHARDS}.json`)
  return (sh && sh[fs]) || []
}

export async function onRequestGet({ request, env }) {
  const raw = (new URL(request.url).searchParams.get('q') || '').slice(0, 200)
  const q = norm(raw)
  if (!q) return json({ error: 'bad-request' }, 400)
  // 威利转写区分大小写（ta / Ta 不同）；照原样查不到时再试全小写
  const hit = (await lookup(env, q)) || (/[A-Z]/.test(q) ? await lookup(env, q.toLowerCase()) : null)
  const rel = await related(env, hit ? hit.k : q)
  const cache = { 'cache-control': 'public, max-age=3600' }
  if (!hit) return json({ q: raw, missing: true, related: rel.slice(0, 120) }, 200, cache)
  const { k, ...entry } = hit
  return json({ q: raw, ...entry, related: rel.filter((x) => norm(x) !== k).slice(0, 120) }, 200, cache)
}
