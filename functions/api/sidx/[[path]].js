// GET /api/sidx/<键名>  →  R2 里 search/<键名> 的原样内容（全文检索的索引分片，见 scripts/search-index.mjs）
// 只转发、不解析，几乎不占服务器计算时间；浏览器缓存 10 分钟，之后凭 ETag 确认有无更新。
const OK = /^(docs\.json|meta\.json|[ucp]\/\d{1,4}\.bin)$/

export async function onRequestGet({ request, params, env }) {
  const key = (Array.isArray(params.path) ? params.path : [params.path]).join('/')
  if (!OK.test(key) || !env.TEXTS) return new Response('Not found', { status: 404 })
  const inm = request.headers.get('if-none-match')
  const obj = await env.TEXTS.get(`search/${key}`, inm ? { onlyIf: { etagDoesNotMatch: inm.replace(/^W\//, '').replace(/"/g, '') } } : undefined)
  if (!obj) return new Response('Not found', { status: 404 })
  const headers = {
    'content-type': key.endsWith('.json') ? 'application/json; charset=utf-8' : 'application/octet-stream',
    'cache-control': 'public, max-age=600',
    etag: obj.httpEtag
  }
  if (!('body' in obj) || !obj.body) return new Response(null, { status: 304, headers })
  return new Response(obj.body, { headers })
}
