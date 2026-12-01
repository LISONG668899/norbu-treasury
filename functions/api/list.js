// GET /api/list?d=<文件夹>  →  [{ title, link }]（该文件夹里各篇经文的清单，从 R2 取）
import { getJson, json, okKey } from './_r2.js'

export async function onRequestGet({ request, env }) {
  const d = (new URL(request.url).searchParams.get('d') || '').replace(/\/+$/, '')
  if (!okKey(d)) return json({ error: 'bad-request' }, 400)
  const list = await getJson(env, `lists/${d}.json`)
  return json(list || [], list ? 200 : 404, { 'cache-control': 'public, max-age=300' })
}
