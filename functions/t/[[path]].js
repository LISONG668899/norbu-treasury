// ============================================================
// 经文网址 /t/<文件夹>/<篇名>：从 R2 取出正文，嵌进网站的外壳页里送给读者。
// 外壳用 VitePress 生成的 404.html（它有完整的页眉、页脚和脚本）；
// 浏览器里由 TextReader.vue 读出嵌入的正文显示，不必再请求一次。
// ============================================================
import { getText, okKey } from '../api/_r2.js'

const SITE = 'པད་མ་དཀར་པོའི་རིག་མཛོད།'
// 与 public/_headers 相同的跨源隔离头（藏文朗读用多线程合成）
const ISO = { 'cross-origin-opener-policy': 'same-origin', 'cross-origin-embedder-policy': 'credentialless' }
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))

async function shell(request, env) {
  for (const p of ['/404.html', '/404']) {
    let r = await env.ASSETS.fetch(new Request(new URL(p, request.url).toString()))
    if (r.status >= 300 && r.status < 400 && r.headers.get('location')) {
      r = await env.ASSETS.fetch(new Request(new URL(r.headers.get('location'), request.url).toString()))
    }
    const html = await r.text()
    if (html.includes('<div id="app"')) return html
  }
  return null
}

export async function onRequestGet({ request, env, params }) {
  const parts = Array.isArray(params.path) ? params.path : [params.path || '']
  const key = parts.join('/').replace(/(\.html)?\/?$/, '')
  const doc = okKey(key) ? await getText(env, key) : null
  let html = await shell(request, env)
  if (!html) return new Response('Not found', { status: 404 })
  if (!doc) {
    return new Response(html, { status: 404, headers: { 'content-type': 'text/html; charset=utf-8', ...ISO } })
  }
  const plain = doc.html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 160)
  html = html
    .replace(/<title>[\s\S]*?<\/title>/, `<title>${esc(doc.title)} | ${SITE}</title>`)
    .replace(/<meta name="description"[^>]*>/, '')
    .replace('</head>', `<meta name="description" content="${esc(plain)}">\n</head>`)
    .replace(
      '</body>',
      `<script id="pk-text-data" type="application/json" data-key="${esc(key)}">` +
        JSON.stringify(doc).replace(/</g, '\\u003c') +
        '</script>\n</body>'
    )
  return new Response(html, {
    status: 200,
    headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'public, max-age=60', ...ISO }
  })
}
