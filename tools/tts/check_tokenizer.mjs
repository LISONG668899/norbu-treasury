// 核对浏览器端分词（public/tts/bo-tokenize.js）与 Python 分词器的结果是否一致
import { readFileSync } from 'node:fs'
import { tokenize } from '../../public/tts/bo-tokenize.js'
const meta = JSON.parse(readFileSync(process.argv[2], 'utf8'))
const samples = JSON.parse(readFileSync(process.argv[3], 'utf8'))
let bad = 0
for (const [k, text] of Object.entries(samples)) {
  const js = tokenize(text, meta)
  const py = meta.check[k]
  const same = JSON.stringify(js) === JSON.stringify(py)
  if (!same) bad++
  let i = 0; while (i < js.length && js[i] === py[i]) i++
  console.log(k, same ? 'same' : `DIFF at ${i} (js ${js.length}, py ${py.length}): js ${js.slice(Math.max(0, i - 6), i + 10)} / py ${py.slice(Math.max(0, i - 6), i + 10)}`)
}
if (bad) process.exit(1)
