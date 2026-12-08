// 用 onnxruntime-web（浏览器同一套 wasm 引擎）在 Node 里跑量化模型，确认浏览器端能用、看合成速度
import { readFileSync } from 'node:fs'
import * as ort from 'onnxruntime-web'
import { tokenize } from '../../public/tts/bo-tokenize.js'
const [model, metaPath, samplesPath] = process.argv.slice(2)
const meta = JSON.parse(readFileSync(metaPath, 'utf8'))
const samples = JSON.parse(readFileSync(samplesPath, 'utf8'))
ort.env.wasm.numThreads = 1
const s = await ort.InferenceSession.create(readFileSync(model), { executionProviders: ['wasm'] })
for (const [k, text] of Object.entries(samples)) {
  // 与经文页一样，按“།”切成不太长的段
  for (const seg of text.split(/(?<=།+)\s*/).filter((x) => x.trim()).slice(0, 2)) {
    const ids = tokenize(seg, meta)
    const t = (a) => new ort.Tensor('int64', BigInt64Array.from(a, (x) => BigInt(x)), [1, a.length])
    const t0 = Date.now()
    const out = await s.run({ input_ids: t(ids), attention_mask: t(ids.map(() => 1)) })
    const n = out[s.outputNames[0]].data.length
    console.log(k, seg.length + ' chars', (n / meta.sampling_rate).toFixed(1) + ' s audio', (Date.now() - t0) + ' ms')
  }
}
