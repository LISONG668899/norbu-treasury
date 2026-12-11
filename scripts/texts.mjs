// ============================================================
// 经文 → Cloudflare R2
// ------------------------------------------------------------
// 经文原稿放在仓库的 texts/ 文件夹，一篇一个 .md 文件：
//
//   texts/<文件夹>/<篇名>.md          （文件夹、篇名只用英文字母、数字、- _，例如 texts/chos-byung/ka/pad-dkar-chos-byung.md）
//   ---
//   title: བསྟན་པ་སྤྱིའི་ཆོས་འབྱུང་…    （篇名，目录和页眉显示的就是它）
//   order: 1                          （可选：在本文件夹清单里的次序，不写就按文件名排）
//   ---
//   正文：可以直接写 HTML（<h1 class="rz-t-title">…</h1><p class="bo">…</p>），
//         也可以只写藏文段落，段与段之间空一行，会自动变成 <p class="bo">。
//
// 网址：/t/<文件夹>/<篇名>。目录页在 frontmatter 写 catalog: { style: list, texts: <文件夹> }，
// 清单会自动从 R2 取出，不用一条条写。
//
// 推送到 GitHub 后，.github/workflows/texts.yml 自动运行本脚本并上传到 R2，只传有改动的。
//   node scripts/texts.mjs build               生成到 .r2/out（本机检查用）
//   node scripts/texts.mjs stage <旧清单.json>  与上次比对：改动的放进 .r2/stage，删掉的写进 .r2/deleted.txt
// ============================================================
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { SearchIndex } from './search-index.mjs'

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..')
const SRC = path.join(ROOT, 'texts')
const OUT = path.join(ROOT, '.r2')
const KEY_OK = /^[A-Za-z0-9][A-Za-z0-9/_.-]*$/

function walk(dir, out = []) {
  if (!fs.existsSync(dir)) return out
  for (const name of fs.readdirSync(dir).sort()) {
    if (name.startsWith('.')) continue
    const full = path.join(dir, name)
    if (fs.statSync(full).isDirectory()) walk(full, out)
    else if (name.endsWith('.md') && name.toLowerCase() !== 'readme.md') out.push(full)
  }
  return out
}

// 只读简单的 “键: 值” frontmatter
function parse(src) {
  src = src.replace(/^﻿/, '').replace(/\r\n?/g, '\n')
  const m = src.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/)
  const fm = {}
  if (m) {
    for (const line of m[1].split('\n')) {
      const kv = line.match(/^([A-Za-z_][\w-]*):\s*(.*)$/)
      if (kv) fm[kv[1]] = kv[2].trim().replace(/^(['"])(.*)\1$/, '$2')
    }
  }
  return { fm, body: m ? m[2] : src }
}

// 藏文断句：单垂符／双垂符（། ༎ 等）后面紧接下一个字时，补一个空格（“…དང་།མཐུག” → “…དང་། མཐུག”）。
// 只补“字或音节点之后的垂符”与“下一个字”之间的空格；“། །”这种已有空格的、篇首“༄༅།།”不动。
// 所有经文（texts/ 下各篇、甘珠尔丹珠尔数据）上传前都过这一道；导入脚本也用同一规则（import_pktc.space_shad）。
export const shadSpace = (s) => s.replace(/(?<=[\u0F40-\u0FBC\u0F0B])([\u0F0D-\u0F11]+)(?=[\u0F40-\u0F6C])/g, '$1 ')
// 断行修正（2026-12-11）：段落之间的“低级断行”，上传前统一修好（原稿与导入时按“། །”拆长段都会造成）：
//   · 段首单独一个垂符（“།ཤེས་པར…”）：这个垂符属于上一段的“ནོ། །”，挪到上一段末尾
//   · 段首是音节点“་”：挪到上一段末尾
//   · 段首是元音、下加字等附加符号（一个字被拆在两段）：与上一段接成一段
//   · 上一段以音节点结尾、下一段紧接正文（一句话被拆成两段）：接成一段
// 页码栏（rz-folio）看作透明：垂符、音节点可以越过页码挪回上一页；“接成一段”只在两段紧挨时做。
const LETTER = /[\u0F40-\u0F6C]/
export function fixBreaks(html) {
  const re = /<(p|div)(\s+class="([^"]*)")?>([\s\S]*?)<\/\1>/g
  const blocks = []
  let m
  while ((m = re.exec(html))) blocks.push({ start: m.index, end: re.lastIndex, tag: m[1], attr: m[2] || '', cls: m[3] || '', inner: m[4], drop: false, dirty: false })
  if (!blocks.length) return html
  const isText = (b) => b.tag === 'p' && /^(bo|bo-verse)(\s|$)/.test(b.cls)
  let prev = null, adjacent = false
  for (const b of blocks) {
    if (b.tag === 'div' && /\brz-folio\b/.test(b.cls)) { adjacent = false; continue }
    if (!isText(b)) { prev = null; continue }
    if (prev) {
      const pv = prev.inner.replace(/\s+$/, '')
      let mm
      if ((mm = b.inner.match(/^།(?![།༎])(?:[ \u00a0]*[།༎]+)*[ \u00a0]*(?=[\u0F40-\u0F6C༼<])/)) && /(^|[^།༎ ])(།|[\u0F40-\u0FBC])$/.test(pv) && !/[།༎][ \u00a0]*[།༎]$/.test(pv)) {
        // 单个垂符：“…ནོ།” + “།ཤེས” → “…ནོ། །”；章末一串（“།   །།”）：→ “…པའོ།། །།”
        const sh = mm[0].replace(/[ \u00a0]+/g, ' ').trim()
        prev.inner = sh === '།' ? pv + ' །' : pv + sh
        b.inner = b.inner.slice(mm[0].length); prev.dirty = b.dirty = true
      } else if ((mm = b.inner.match(/^་+/)) && /[\u0F40-\u0FBC]$/.test(pv)) {
        prev.inner = pv + mm[0]; b.inner = b.inner.slice(mm[0].length).replace(/^[ \u00a0]+/, ''); prev.dirty = b.dirty = true
      } else if (adjacent && prev.cls === b.cls && (/^[\u0F71-\u0FBC]/.test(b.inner) || (/་$/.test(pv) && LETTER.test(b.inner[0] || '')))) {
        prev.inner = pv + b.inner; b.drop = true; prev.dirty = true
        continue                                   // 并进上一段：上一段仍是“上一段”
      }
    }
    if (!b.inner.trim()) { b.drop = true; continue }
    prev = b; adjacent = true
  }
  // 篇末的短句（“།།”“མངྒ་ལཾ།།”“དགེའོ།།”之类，各自成段）：接到最后一段正文的末尾，不单独成行
  // 正文中间只有垂符的段（“།།”）也接到上一段末尾
  const plain = (b) => b.inner.replace(/<[^>]+>/g, '').trim()
  const live = blocks.filter((b) => !b.drop && !(b.tag === 'div' && /\brz-folio\b/.test(b.cls)))
  let k = live.length - 1
  const tail = []
  while (k > 0 && live[k].tag === 'p' && /^bo(\s|$)/.test(live[k].cls) && plain(live[k]).length <= 40) tail.unshift(live[k--])
  if (tail.length && k >= 0 && isText(live[k]) && plain(live[k]).length > 40) {
    const t = live[k]
    t.inner = t.inner.replace(/\s+$/, '') + ' ' + tail.map((b) => b.inner.trim()).join(' ')
    t.dirty = true
    for (const b of tail) b.drop = true
  }
  for (let i = 1; i < live.length; i++) {
    const b = live[i], p = live[i - 1]
    if (b.drop || p.drop || !isText(b) || !isText(p)) continue
    if (/^[།༎\s]+$/.test(plain(b))) { p.inner = p.inner.replace(/\s+$/, '') + ' ' + plain(b); p.dirty = true; b.drop = true; live[i] = p }
  }
  let out = '', at = 0
  for (const b of blocks) {
    if (!b.drop && !b.dirty) continue
    out += html.slice(at, b.start)
    if (!b.drop) out += `<${b.tag}${b.attr}>${b.inner}</${b.tag}>`
    at = b.end
    if (b.drop && html[at] === '\n') at++
  }
  return out + html.slice(at)
}
const escHtml = (s) => s.replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]))
function toHtml(body) {
  let s = shadSpace(body.replace(/<!--[\s\S]*?-->/g, '')).trim()
  // 去掉外层 <div class="rz-text">（阅读页自己会加）
  const wrap = s.match(/^<div class="rz-text"[^>]*>([\s\S]*)<\/div>$/)
  if (wrap) s = wrap[1].trim()
  if (/<(p|h[1-6]|div)\b/i.test(s)) return fixBreaks(s.replace(/\n{2,}/g, '\n'))
  return s.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean)
    .map((p) => `<p class="bo">${escHtml(p.replace(/\n/g, ' '))}</p>`).join('\n')
}

// ---------- 德格甘珠尔、丹珠尔：直接取自藏汉佛教精华网站（dharma-trove）已整理好的数据 ----------
// CANON_DIR = dharma-trove 仓库的 docs/public/canon（GitHub Actions 自动取来）；不设就跳过。
// 每一部经按“函”拆开：同一部经跨几函，就在每一函里各出现一次，只含该函的叶面。
export const CANON = [
  {
    coll: 'kangyur', prefix: 'ka-bstan',
    secs: {
      'འདུལ་བ།': 'dul-ba', 'འབུམ།': 'bum', 'ཉི་ཁྲི།': 'nyi-khri', 'ཁྲི་བརྒྱད།': 'khri-brgyad', 'ཁྲི་པ།': 'khri-pa',
      'བརྒྱད་སྟོང་པ།': 'brgyad-stong', 'ཤེས་རབ་སྣ་ཚོགས།': 'sher-sna-tshogs', 'ཕལ་ཆེན།': 'phal-chen',
      'དཀོན་བརྩེགས།': 'dkon-brtsegs', 'མདོ་སྡེ།': 'mdo-sde', 'རྒྱུད་འབུམ།': 'rgyud-bum', 'རྙིང་རྒྱུད།': 'rnying-rgyud',
      'དྲི་མེད་འོད།': 'dri-med-od', 'གཟུངས་འདུས།': 'gzungs-dus', 'དཀར་ཆག': 'dkar-chag'
    }
  },
  {
    coll: 'tengyur', prefix: 'bstan-gyur',
    secs: {
      'བསྟོད་ཚོགས།': 'bstod-tshogs', 'རྒྱུད་འགྲེལ།': 'rgyud-grel', 'ཤེར་ཕྱིན།': 'sher-phyin', 'དབུ་མ།': 'dbu-ma',
      'མདོ་སྡེ།': 'mdo-grel', 'སེམས་ཙམ།': 'sems-tsam', 'མངོན་པ།': 'mngon-pa', 'འདུལ་བ།': 'dul-ba',
      'སྐྱེས་རབས།': 'skyes-rabs', 'འཁྲི་ཤིང།': 'khri-shing', 'སྤྲིང་ཡིག': 'spring-yig', 'ཚད་མ།': 'tshad-ma',
      'སྒྲ་མདོ།': 'sgra-mdo', 'གསོ་རིག': 'gso-rig', 'སྣ་ཚོགས།': 'sna-tshogs', 'དཀར་ཆག': 'dkar-chag'
    }
    // 第 213 函（目录）2026-12-02 已补进藏汉佛教精华的数据，这里直接取用
  }
]

/** 篇名末尾加 །（ཀ ག ཤ 结尾照例不加；ང 后保留 ་） */
export function withShad(t) {
  t = t.trim().replace(/[།༎\s]+$/, '')
  t = t.replace(/(?<!ང)་$/, '')
  return /[ཀགཤ][ཱ-྄]*$/.test(t) ? t : t + '།'
}

function* canonItems(dir) {
  for (const c of CANON) {
    const base = path.join(dir, c.coll)
    if (!fs.existsSync(path.join(base, 'catalog.json'))) continue
    const catalog = JSON.parse(fs.readFileSync(path.join(base, 'catalog.json'), 'utf8'))
    const volList = JSON.parse(fs.readFileSync(path.join(base, 'vols.json'), 'utf8'))
    const vols = Object.fromEntries(volList.map(([n, sec]) => [n, sec]))
    const letter = Object.fromEntries(volList.map(([n, , l]) => [n, l || '']))
    const pad = (n) => String(n).padStart(3, '0')
    for (let i = 0; i < catalog.length; i++) {
      const e = catalog[i]
      // 原数据按固定页数切块，块尾常跨进下一函（下一函的扉页“…བཞུགས་སོ”和开头几页仍记在上一函名下）。
      // 这里逐页看页码前的函字母：字母变成下一函的字母，就归到下一函；各函扉页（1a，只有一行函名）略去。
      // 2026-12-02 已与 Esukhia 德格甘珠尔（按 Toh 标记的全文）逐页核对：此法与之完全一致。
      const byVol = new Map()
      let cur = null
      e.parts.forEach(([vol], k) => {
        if (cur === null || Number(vol) > Number(cur)) cur = vol
        const d = JSON.parse(fs.readFileSync(path.join(base, e.t, `${k + 1}.json`), 'utf8'))
        for (const [label, text] of d.paras) {
          const m = /^(?:(\S+) )?(\d+[ab])$/.exec(label)
          const lt = m ? m[1] || '' : null
          if (lt !== null && lt !== letter[cur]) {
            const nx = pad(Number(cur) + 1)
            if (letter[nx] === lt) cur = nx
          }
          if (m && m[2] === '1a' && text.length < 200) continue   // 扉页只有一行函名（目录函的 1a 有正文，保留）
          if (!byVol.has(cur)) byVol.set(cur, [])
          byVol.get(cur).push([label, text])
        }
      })
      for (const [vol, paras] of byVol) {
        const sec = c.secs[vols[vol] || e.sec]
        if (!sec) throw new Error(`未知部类：${vols[vol] || e.sec}（${c.coll} ${e.t}）`)
        const out = [`<h1 class="rz-t-title">${escHtml(withShad(e.title))}</h1>`]
        for (const [label, text] of paras) {
          // “#”是 Esukhia 标的对勘本校注插入点，读者用不上，去掉
          out.push(`<div class="rz-folio">${escHtml(label)}</div>`, `<p class="bo">${escHtml(shadSpace(text.replace(/#/g, '')))}</p>`)
        }
        yield { key: `${c.prefix}/${sec}/${vol}/${e.t}`, title: withShad(e.title), order: i, html: fixBreaks(out.join('\n')) }
      }
    }
  }
}

function* sourceItems() {
  const errors = []
  for (const file of walk(SRC)) {
    const key = path.relative(SRC, file).split(path.sep).join('/').replace(/\.md$/, '')
    if (!KEY_OK.test(key)) { errors.push(`文件名只能用英文字母、数字、- _：${key}`); continue }
    const { fm, body } = parse(fs.readFileSync(file, 'utf8'))
    const title = (fm.title || '').trim()
    if (!title) { errors.push(`缺少 title：${key}`); continue }
    yield { key, title, order: fm.order !== undefined && fm.order !== '' && !isNaN(Number(fm.order)) ? Number(fm.order) : Infinity, html: toHtml(body) }
  }
  if (errors.length) {
    console.error(errors.join('\n'))
    process.exit(1)
  }
  if (process.env.CANON_DIR) yield* canonItems(process.env.CANON_DIR)
}

/** 逐个产出 [R2 键名, 内容]：每篇经文，最后是各文件夹清单与篇名索引 */
function* build() {
  const lists = {}
  const titles = []
  // 全文检索索引（见 search-index.mjs）。SEARCH_DOCS_OLD = 上次上传的 search/docs.json，用来沿用文章编号
  let prevDocs = null
  try { if (process.env.SEARCH_DOCS_OLD) prevDocs = JSON.parse(fs.readFileSync(process.env.SEARCH_DOCS_OLD, 'utf8')) } catch {}
  const idx = new SearchIndex(prevDocs)
  for (const it of sourceItems()) {
    // “<” 写成 \u003c（仍是合法 JSON）：/t/ 页把正文原样嵌进网页时不必再逐字转义
    yield [`texts/${it.key}.json`, JSON.stringify({ title: it.title, html: it.html }).replace(/</g, '\\u003c')]
    idx.add(it.key, it.title, it.html)
    const dir = it.key.includes('/') ? it.key.slice(0, it.key.lastIndexOf('/')) : ''
    ;(lists[dir] ||= []).push({ title: it.title, link: `/t/${it.key}`, order: it.order, key: it.key })
    titles.push([it.key, it.title])
  }
  for (const [dir, items] of Object.entries(lists)) {
    if (!dir) continue
    items.sort((a, b) => a.order - b.order || a.key.localeCompare(b.key))
    yield [`lists/${dir}.json`, JSON.stringify(items.map(({ title, link }) => ({ title, link })))]
  }
  yield ['_index/titles.json', JSON.stringify(titles)]
  yield* idx.finish()
}

const sha = (s) => crypto.createHash('sha1').update(s).digest('hex')

const [cmd, oldPath] = process.argv.slice(2)
fs.rmSync(OUT, { recursive: true, force: true })
const write = (dir, k, v) => {
  const f = path.join(dir, k)
  fs.mkdirSync(path.dirname(f), { recursive: true })
  fs.writeFileSync(f, v)
}
if (cmd === 'build') {
  let n = 0
  for (const [k, v] of build()) { write(path.join(OUT, 'out'), k, v); n++ }
  console.log(`已生成 ${n} 个文件到 .r2/out`)
} else if (cmd === 'stage') {
  let old = {}
  try { old = JSON.parse(fs.readFileSync(oldPath, 'utf8')) } catch {}
  const manifest = {}
  let changed = 0, texts = 0, bytes = 0
  for (const [k, v] of build()) {
    manifest[k] = sha(v)
    if (k.startsWith('texts/')) texts++
    if (old[k] !== manifest[k]) { write(path.join(OUT, 'stage'), k, v); changed++; bytes += Buffer.byteLength(v) }
  }
  const deleted = Object.keys(old).filter((k) => !(k in manifest))
  fs.mkdirSync(OUT, { recursive: true })
  fs.writeFileSync(path.join(OUT, 'deleted.txt'), deleted.join('\n') + (deleted.length ? '\n' : ''))
  fs.writeFileSync(path.join(OUT, '_manifest.json'), JSON.stringify(manifest))
  console.log(`经文 ${texts} 篇；本次上传 ${changed} 个文件（${(bytes / 1048576).toFixed(1)} MB），删除 ${deleted.length} 个`)
} else if (cmd === 'pages') {
  // 生成甘珠尔、丹珠尔的目录页：部类（第二层）→ 函的小房子（第三层）→ 本函各篇（清单从 R2 取）
  const dir = process.env.CANON_DIR
  if (!dir) { console.error('请设置 CANON_DIR'); process.exit(1) }
  const page = (title, comment, catalog) => `---\nlayout: page\ntitle: ${title}\n# ${comment}\nsearch: false\ncatalog:\n${catalog}---\n\n<Catalog />\n`
  for (const c of CANON) {
    const vols = JSON.parse(fs.readFileSync(path.join(dir, c.coll, 'vols.json'), 'utf8')).concat(c.extraVols || [])  // extraVols：数据里缺的函（经文放 texts/ 下）
    const root = path.join(ROOT, c.prefix)
    for (const name of fs.readdirSync(root)) {
      if (fs.statSync(path.join(root, name)).isDirectory()) fs.rmSync(path.join(root, name), { recursive: true })
    }
    for (const [secBo, sec] of Object.entries(c.secs)) {
      const mine = vols.filter(([, s]) => s === secBo)
      if (!mine.length) continue
      const items = mine.map(([n, , letter]) =>
        `    - title: ${letter || secBo}\n      link: /${c.prefix}/${sec}/${n}/\n`).join('')
      write(root, `${sec}/index.md`, page(secBo, '第三层：函（藏文字母小房子）。由 node scripts/texts.mjs pages 生成', `  style: shrine\n  items:\n${items}`))
      for (const [n, , letter] of mine) {
        write(root, `${sec}/${n}/index.md`, page(letter || secBo, '本函各篇：清单存放在 R2（由 GitHub Actions 从藏汉佛教精华的数据生成）',
          `  style: list\n  texts: ${c.prefix}/${sec}/${n}\n`))
      }
    }
    console.log(`${c.prefix}: ${Object.keys(c.secs).length} 部类，${vols.length} 函`)
  }
} else {
  console.error('用法：node scripts/texts.mjs build | stage <旧清单.json> | pages')
  process.exit(1)
}
