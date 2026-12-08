// ============================================================
// 朗读模型与试听音频：/models/<模型>/… → R2 存储桶 lotustrove-texts（绑定 TEXTS）里同名的键
// 例如 /models/mms-tts-khg/model_q8.onnx。由 .github/workflows/tts-model.yml 上传。
// 支持 Range（Safari 播放 MP3 需要）。
// ============================================================
const OK = /^\/models\/[\w.-]+\/(?:[\w.-]+\/)?[\w.-]+\.(onnx|json|mp3)$/
const TYPE = { onnx: 'application/octet-stream', json: 'application/json; charset=utf-8', mp3: 'audio/mpeg' }

export async function onRequestGet({ request, env }) {
  const path = decodeURIComponent(new URL(request.url).pathname)
  const m = path.match(OK)
  if (!m || !env.TEXTS) return new Response(null, { status: 404 })
  const key = path.slice(1)
  const range = request.headers.get('range')
  let r = null
  const mm = range && range.match(/^bytes=(\d*)-(\d*)$/)
  if (mm && (mm[1] || mm[2])) {
    if (mm[1]) {
      const offset = Number(mm[1])
      r = mm[2] ? { offset, length: Number(mm[2]) - offset + 1 } : { offset }
    } else r = { suffix: Number(mm[2]) }
  }
  const o = await env.TEXTS.get(key, r ? { range: r } : undefined)
  if (!o) return new Response(null, { status: 404 })
  const h = {
    'content-type': TYPE[m[1]],
    'cache-control': m[1] === 'json' ? 'public, max-age=300' : 'public, max-age=86400',
    'accept-ranges': 'bytes',
    'access-control-allow-origin': '*',
    etag: o.httpEtag,
  }
  if (r && o.range) {
    const start = o.range.offset ?? (o.size - (o.range.suffix ?? 0))
    const len = o.range.length ?? (o.size - start)
    h['content-range'] = `bytes ${start}-${start + len - 1}/${o.size}`
    h['content-length'] = String(len)
    return new Response(o.body, { status: 206, headers: h })
  }
  h['content-length'] = String(o.size)
  return new Response(o.body, { headers: h })
}
