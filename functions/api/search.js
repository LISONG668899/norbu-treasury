// GET /api/search?q=…  →  [{ path, title }]
// 搜索存放在 R2 的经文篇名（站内页面的全文搜索仍由浏览器里的本地索引完成）。
// 藏文按音节点切分，所有音节都要出现在篇名里（与站内搜索规则一致）。
import { getJson, json } from './_r2.js'

const split = (s) => s.split(/[\s\p{Z}\p{P}༄-༔༴༶༸༺-༽]+/u).filter(Boolean)

// 篇名索引在同一个服务器实例里缓存 5 分钟
let cache = { at: 0, list: null }
async function titles(env) {
  if (cache.list && Date.now() - cache.at < 300000) return cache.list
  const list = (await getJson(env, '_index/titles.json')) || []
  cache = { at: Date.now(), list }
  return list
}

export async function onRequestGet({ request, env }) {
  const q = (new URL(request.url).searchParams.get('q') || '').trim().slice(0, 64)
  const terms = split(q)
  if (!terms.length) return json([])
  const out = []
  for (const [k, title] of await titles(env)) {
    if (terms.every((w) => title.includes(w))) {
      out.push({ path: `/t/${k}`, title })
      if (out.length >= 30) break
    }
  }
  return json(out, 200, { 'cache-control': 'public, max-age=60' })
}
