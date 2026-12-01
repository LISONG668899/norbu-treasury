// GET /api/text?k=<文件夹>/<篇名>  →  { title, html }（从 R2 取一篇经文）
import { getText, json, okKey } from './_r2.js'

export async function onRequestGet({ request, env }) {
  const k = new URL(request.url).searchParams.get('k') || ''
  if (!okKey(k)) return json({ error: 'bad-request' }, 400)
  const doc = await getText(env, k)
  if (!doc) return json({ error: 'not-found' }, 404)
  return json(doc, 200, { 'cache-control': 'public, max-age=300' })
}
