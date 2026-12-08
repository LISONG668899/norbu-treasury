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
  console.log(k, same ? 'same' : 'DIFF\n js ' + js.join(',') + '\n py ' + py.join(','))
}
if (bad) process.exit(1)
