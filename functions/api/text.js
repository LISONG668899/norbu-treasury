// GET /api/text?k=<文件夹>/<篇名>  →  { title, html }（从 R2 取一篇经文）
// 直接把 R2 里的文件原样流式送出：不在服务器上解析、重组 JSON（长篇有几 MB，解析很费时），
// 浏览器边收边接，Cloudflare 自动压缩。
import { json, okKey } from './_r2.js'

export async function onRequestGet({ request, env }) {
  const k = new URL(request.url).searchParams.get('k') || ''
  if (!okKey(k)) return json({ error: 'bad-request' }, 400)
  if (!env.TEXTS) return json({ error: 'not-found' }, 404)
  const inm = request.headers.get('if-none-match')
  const obj = await env.TEXTS.get(`texts/${k}.json`, inm ? { onlyIf: { etagDoesNotMatch: inm.replace(/^W\//, '').replace(/"/g, '') } } : undefined)
  if (!obj) return json({ error: 'not-found' }, 404)
  const headers = { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=300', etag: obj.httpEtag }
  if (!('body' in obj)) return new Response(null, { status: 304, headers })
  return new Response(obj.body, { headers })
}
