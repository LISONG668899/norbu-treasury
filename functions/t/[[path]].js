// ============================================================
// 经文网址 /t/<文件夹>/<篇名>：从 R2 取出正文，嵌进网站的外壳页里送给读者。
// 外壳用 VitePress 生成的 404.html（它有完整的页眉、页脚和脚本）；
// 浏览器里由 TextReader.vue 读出嵌入的正文显示，不必再请求一次。
// ============================================================
import { okKey } from '../api/_r2.js'

const MOVED = /^gsung-bum\/(tilopa|naropa|marpa|milarepa|gampopa|phag-mo-gru-pa|gling-ras-pa|gtsang-pa-rgya-ras|rgyal-dbang-chos-rje|lo-ras-pa|rgod-tshang-pa|seng-ge-mtshan-dgu|ba-ra-ba|padma-dkar-po|sangs-rgyas-rdo-rje)\//
const SITE = 'པད་མ་དཀར་པོའི་རིག་མཛོད།'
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

// 篇名在文件开头：{"title":"…","html":"…"}（scripts/texts.mjs 写成这样）——只取篇名，不解析整篇
function titleOf(raw) {
  const m = raw.slice(0, 4000).match(/^\{"title":("(?:[^"\\]|\\.)*")/)
  try { return m ? JSON.parse(m[1]) : '' } catch { return '' }
}

export async function onRequestGet({ request, env, params }) {
  const parts = Array.isArray(params.path) ? params.path : [params.path || '']
  const key = parts.join('/').replace(/(\.html)?\/?$/, '')
  // 2026-12-12 竹巴噶举诸师文集从 gsung-bum/ 移到 druk-gsung-bum/：旧网址跳到新网址
  const moved = key.match(MOVED)
  if (moved) {
    const u = new URL(request.url)
    u.pathname = '/t/druk-gsung-bum/' + key.slice('gsung-bum/'.length)
    return Response.redirect(u.toString(), 301)
  }
  // 正文原样取出（几 MB 的长篇也不在服务器上解析、重组 JSON，免得拖慢）
  const obj = okKey(key) && env.TEXTS ? await env.TEXTS.get(`texts/${key}.json`) : null
  const [raw, shellHtml] = await Promise.all([obj ? obj.text() : null, shell(request, env)])
  let html = shellHtml
  if (!html) return new Response('Not found', { status: 404 })
  if (!raw) {
    return new Response(html, { status: 404, headers: { 'content-type': 'text/html; charset=utf-8' } })
  }
  const title = titleOf(raw)
  // 摘要：只看开头一小段
  const head = raw.slice(0, 6000).replace(/^\{"title":"(?:[^"\\]|\\.)*","html":"/, '')
    .replace(/\\u003c/g, '<').replace(/\\n/g, ' ').replace(/\\"/g, '"').replace(/"\}\s*$/, '')
  const plain = head.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 160)
  // 嵌进网页时 “<” 必须转义（texts.mjs 已在生成时转好；旧文件才需要在这里转）
  const data = raw.indexOf('<') >= 0 ? raw.replace(/</g, '\\u003c') : raw
  html = html
    .replace(/<title>[\s\S]*?<\/title>/, `<title>${esc(title)} | ${SITE}</title>`)
    .replace(/<meta name="description"[^>]*>/, '')
    .replace('</head>', `<meta name="description" content="${esc(plain)}">\n</head>`)
  const i = html.lastIndexOf('</body>')
  const out = html.slice(0, i) + `<script id="pk-text-data" type="application/json" data-key="${esc(key)}">` + data + '</script>\n' + html.slice(i)
  return new Response(out, {
    status: 200,
    headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'public, max-age=60' }
  })
}
