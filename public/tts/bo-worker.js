// ============================================================
// 藏文朗读的后台线程（经文页的朗读按钮用，见 .vitepress/theme/components/ReadAloud.vue）
// 模型：Meta MMS 康区藏语 facebook/mms-tts-khg，ONNX（用哪一种精度见 meta.json 的 use），
// 第一次下载后存进浏览器的 Cache Storage，以后直接取用；合成全在读者本机进行，不经服务器。
// 消息：
//   页面 → 线程  { type: 'init' }                   载入模型
//                { type: 'synth', id, text }         合成一段，结果按顺序回传
//                { type: 'cancel' }                  清掉还没合成的段
//   线程 → 页面  { type: 'progress', loaded, total } 下载进度（字节）
//                { type: 'ready' }
//                { type: 'audio', id, wav, seconds } 一段的 WAV（ArrayBuffer）
//                { type: 'error', id?, message }
// ============================================================
import * as ort from './ort/ort.wasm.min.mjs'
import { tokenize } from './bo-tokenize.js'

const MODEL = '/models/mms-tts-khg/'
const CACHE = 'pk-tts-models'

// onnxruntime-web 1.20.1 放在本站 /tts/ort/（多线程要求引擎文件与网页同源）。
// 网站发送了跨源隔离的响应头（public/_headers、functions/t），浏览器支持时可用多线程，合成快几倍；
// 不支持的浏览器（如 Safari）用单线程，句与句之间可能稍有停顿。
ort.env.wasm.wasmPaths = new URL('./ort/', import.meta.url).href
ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.max(1, Math.min(4, navigator.hardwareConcurrency || 1)) : 1

let meta = null
let session = null
let loading = null
const queue = []
let working = false

async function cachedFetch(url, onProgress) {
  let cache = null
  try { cache = await caches.open(CACHE) } catch {}
  if (cache) {
    const hit = await cache.match(url)
    if (hit) return new Uint8Array(await hit.arrayBuffer())
  }
  const r = await fetch(url)
  if (!r.ok) throw new Error('model ' + r.status)
  const total = Number(r.headers.get('content-length')) || 0
  const reader = r.body.getReader()
  const parts = []
  let loaded = 0
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    parts.push(value)
    loaded += value.length
    onProgress?.(loaded, total)
  }
  const buf = new Uint8Array(loaded)
  let o = 0
  for (const p of parts) { buf.set(p, o); o += p.length }
  if (cache) {
    try {
      // 旧版本的模型删掉，只留当前这一份
      for (const req of await cache.keys()) if (req.url.includes(MODEL) && req.url !== new URL(url, self.location.href).href) await cache.delete(req)
      await cache.put(url, new Response(buf, { headers: { 'content-type': 'application/octet-stream' } }))
    } catch {}
  }
  return buf
}

function init(variant) {
  if (!loading) {
    loading = (async () => {
      const r = await fetch(MODEL + 'meta.json', { cache: 'no-cache' })
      if (!r.ok) throw new Error('meta ' + r.status)
      meta = await r.json()
      const file = meta.files[variant || meta.use || 'q8']
      const url = MODEL + file + '?v=' + (meta.version || '1')
      const bytes = await cachedFetch(url, (loaded, total) => postMessage({ type: 'progress', loaded, total }))
      session = await ort.InferenceSession.create(bytes, { executionProviders: ['wasm'] })
    })()
    loading.catch(() => { loading = null })
  }
  return loading
}

function wav(samples, rate) {
  const buf = new ArrayBuffer(44 + samples.length * 2)
  const d = new DataView(buf)
  const w = (o, s) => { for (let i = 0; i < s.length; i++) d.setUint8(o + i, s.charCodeAt(i)) }
  w(0, 'RIFF'); d.setUint32(4, 36 + samples.length * 2, true); w(8, 'WAVEfmt ')
  d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true)
  d.setUint32(24, rate, true); d.setUint32(28, rate * 2, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true)
  w(36, 'data'); d.setUint32(40, samples.length * 2, true)
  for (let i = 0; i < samples.length; i++) d.setInt16(44 + i * 2, Math.max(-1, Math.min(1, samples[i])) * 0x7fff, true)
  return buf
}

async function synth(text) {
  const ids = tokenize(text, meta)
  if (ids.length < 3) return wav(new Float32Array(Math.round(meta.sampling_rate * 0.2)), meta.sampling_rate)
  const t = (arr) => new ort.Tensor('int64', BigInt64Array.from(arr, (x) => BigInt(x)), [1, arr.length])
  const out = await session.run({ input_ids: t(ids), attention_mask: t(ids.map(() => 1)) })
  const pcm = out[session.outputNames[0]].data
  // 段尾留一点停顿
  const pause = Math.round(meta.sampling_rate * 0.18)
  const all = new Float32Array(pcm.length + pause)
  all.set(pcm, 0)
  return wav(all, meta.sampling_rate)
}

async function pump() {
  if (working) return
  working = true
  try {
    while (queue.length) {
      const job = queue.shift()
      try {
        await init()
        const buf = await synth(job.text)
        postMessage({ type: 'audio', id: job.id, wav: buf, seconds: (buf.byteLength - 44) / 2 / meta.sampling_rate }, [buf])
      } catch (e) {
        postMessage({ type: 'error', id: job.id, message: String(e?.message || e) })
      }
    }
  } finally {
    working = false
  }
}

self.onmessage = async (e) => {
  const m = e.data || {}
  if (m.type === 'init') {
    try { await init(m.variant); postMessage({ type: 'ready', threads: ort.env.wasm.numThreads }) }
    catch (err) { postMessage({ type: 'error', message: String(err?.message || err) }) }
  } else if (m.type === 'synth') {
    queue.push({ id: m.id, text: m.text })
    pump()
  } else if (m.type === 'cancel') {
    queue.length = 0
  }
}
