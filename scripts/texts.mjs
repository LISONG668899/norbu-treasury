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

const escHtml = (s) => s.replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]))
function toHtml(body) {
  let s = body.replace(/<!--[\s\S]*?-->/g, '').trim()
  // 去掉外层 <div class="rz-text">（阅读页自己会加）
  const wrap = s.match(/^<div class="rz-text"[^>]*>([\s\S]*)<\/div>$/)
  if (wrap) s = wrap[1].trim()
  if (/<(p|h[1-6]|div)\b/i.test(s)) return s.replace(/\n{2,}/g, '\n')
  return s.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean)
    .map((p) => `<p class="bo">${escHtml(p.replace(/\n/g, ' '))}</p>`).join('\n')
}

function build() {
  const files = {}           // R2 键名 → 内容
  const lists = {}           // 文件夹 → [{ title, link, order, key }]
  const titles = []
  const errors = []
  for (const file of walk(SRC)) {
    const key = path.relative(SRC, file).split(path.sep).join('/').replace(/\.md$/, '')
    if (!KEY_OK.test(key)) { errors.push(`文件名只能用英文字母、数字、- _：${key}`); continue }
    const { fm, body } = parse(fs.readFileSync(file, 'utf8'))
    const title = (fm.title || '').trim()
    if (!title) { errors.push(`缺少 title：${key}`); continue }
    files[`texts/${key}.json`] = JSON.stringify({ title, html: toHtml(body) })
    const dir = key.includes('/') ? key.slice(0, key.lastIndexOf('/')) : ''
    ;(lists[dir] ||= []).push({ title, link: `/t/${key}`, order: Number(fm.order) || Infinity, key })
    titles.push([key, title])
  }
  for (const [dir, items] of Object.entries(lists)) {
    if (!dir) continue
    items.sort((a, b) => a.order - b.order || a.key.localeCompare(b.key))
    files[`lists/${dir}.json`] = JSON.stringify(items.map(({ title, link }) => ({ title, link })))
  }
  files['_index/titles.json'] = JSON.stringify(titles)
  if (errors.length) {
    console.error(errors.join('\n'))
    process.exit(1)
  }
  return files
}

const sha = (s) => crypto.createHash('sha1').update(s).digest('hex')
function writeAll(dir, files) {
  for (const [k, v] of Object.entries(files)) {
    const f = path.join(dir, k)
    fs.mkdirSync(path.dirname(f), { recursive: true })
    fs.writeFileSync(f, v)
  }
}

const [cmd, oldPath] = process.argv.slice(2)
const files = build()
fs.rmSync(OUT, { recursive: true, force: true })
if (cmd === 'build') {
  writeAll(path.join(OUT, 'out'), files)
  console.log(`已生成 ${Object.keys(files).length} 个文件到 .r2/out`)
} else if (cmd === 'stage') {
  let old = {}
  try { old = JSON.parse(fs.readFileSync(oldPath, 'utf8')) } catch {}
  const manifest = {}
  const changed = {}
  for (const [k, v] of Object.entries(files)) {
    manifest[k] = sha(v)
    if (old[k] !== manifest[k]) changed[k] = v
  }
  const deleted = Object.keys(old).filter((k) => !(k in manifest))
  writeAll(path.join(OUT, 'stage'), changed)
  fs.writeFileSync(path.join(OUT, 'deleted.txt'), deleted.join('\n') + (deleted.length ? '\n' : ''))
  fs.writeFileSync(path.join(OUT, '_manifest.json'), JSON.stringify(manifest))
  const n = Object.keys(files).filter((k) => k.startsWith('texts/')).length
  console.log(`经文 ${n} 篇；本次上传 ${Object.keys(changed).length} 个文件，删除 ${deleted.length} 个`)
} else {
  console.error('用法：node scripts/texts.mjs build | stage <旧清单.json>')
  process.exit(1)
}
