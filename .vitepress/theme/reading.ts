// ============================================================
// 阅读进度（不注册、不上传）：每篇读过的经文，不管收没收藏，都在读者自己浏览器里记下读到哪里。
// 记的是“读到第几段”（正文里第几个段落），不是滚动比例——换了字号、换了屏幕宽窄，仍能回到同一段。
// 每条：{ path, title, para: 段落序号, pct: 0–100 读到的大约百分比, at: 时间 }
// 最多留最近读过的 300 篇；收藏页“最近阅读”、目录里的“已读 xx%”都从这里来。
// ============================================================
import { ref } from 'vue'

export interface ReadPos {
  path: string
  title: string
  para: number      // 段落序号（-1 = 旧记录，只有百分比）
  off?: number      // 段落里的第几个字（屏幕顶部那一行的开头）；长段落也能准确回到那一行
  pct: number      // 当前所在位置的百分比（用于“接着上次读”）
  max?: number     // 读到过的最远处（目录进度线、收藏页按这个显示；往回翻不会把进度拉低）
  at: number
}

const KEY = 'pk-reading'
const MAX = 300
export const reading = ref<ReadPos[]>([])

export function loadReading() {
  try {
    const raw = localStorage.getItem(KEY)
    reading.value = raw ? JSON.parse(raw) : []
  } catch {
    reading.value = []
  }
  // 旧版收藏里记的滚动比例：没有阅读记录的，转过来（只做一次）
  try {
    const old = JSON.parse(localStorage.getItem('pk-saved') || '[]')
    let changed = false
    for (const s of old) {
      if (s.pos > 0.01 && !reading.value.some((r) => r.path === s.path)) {
        reading.value.push({ path: s.path, title: s.title, para: -1, pct: Math.round(s.pos * 100), at: s.savedAt || 0 })
        changed = true
      }
    }
    if (changed) persist()
  } catch {}
}
function persist() {
  try { localStorage.setItem(KEY, JSON.stringify(reading.value.slice(0, MAX))) } catch {}
}
export const getReading = (path: string) => reading.value.find((r) => r.path === path)
/** 显示用的阅读进度：读到过的最远处 */
export const readPct = (r: ReadPos) => Math.max(r.pct || 0, r.max || 0)

export function setReading(path: string, title: string, para: number, off: number, pct: number) {
  const old = getReading(path)
  const rest = reading.value.filter((r) => r.path !== path)
  const max = Math.max(pct, old ? readPct(old) : 0)
  reading.value = [{ path, title: title || old?.title || '', para, off, pct, max, at: Date.now() }, ...rest].slice(0, MAX)
  persist()
}
export function removeReading(path: string) {
  reading.value = reading.value.filter((r) => r.path !== path)
  persist()
}
export function clearReading() {
  reading.value = []
  persist()
}

// ---------- 正文里的“段落”：.rz-text 下一层的块（标题、段落、偈颂、页码栏等） ----------
export function blocksOf(root: HTMLElement): HTMLElement[] {
  return Array.from(root.children).filter((e) => !(e as HTMLElement).classList.contains('pk-lastread')) as HTMLElement[]
}
/** 当前屏幕顶部（页眉下面）正在读的位置：[段落序号, 段内第几个字] */
export function topPos(root: HTMLElement, headerH: number): [number, number] {
  const bs = blocksOf(root)
  let i = bs.findIndex((b) => b.getBoundingClientRect().bottom > headerH + 8)
  if (i < 0) return [Math.max(0, bs.length - 1), 0]
  const b = bs[i]
  const r = b.getBoundingClientRect()
  if (r.top >= headerH) return [i, 0]
  // 段落的开头已经滚到页眉上面：取屏幕顶部第一行开头的那个字
  const y = headerH + 14, x = r.left + 4
  const d = document as any
  let node: Node | null = null, o = 0
  if (d.caretRangeFromPoint) { const rg = d.caretRangeFromPoint(x, y); if (rg) { node = rg.startContainer; o = rg.startOffset } }
  else if (d.caretPositionFromPoint) { const cp = d.caretPositionFromPoint(x, y); if (cp) { node = cp.offsetNode; o = cp.offset } }
  if (!node || !b.contains(node)) return [i, 0]
  const pre = document.createRange()
  pre.setStart(b, 0)
  pre.setEnd(node, o)
  let n = pre.toString().length
  // 本页插着的“上次读到这里”标记不算字数
  b.querySelectorAll('.pk-lastread-in').forEach((m) => { if (pre.intersectsNode(m)) n -= (m.textContent || '').length })
  return [i, Math.max(0, n)]
}
/** 在段落里第 off 个字的位置（往前退到最近的断句处）插入标记元素 */
export function insertAt(block: HTMLElement, off: number, el: HTMLElement) {
  if (off <= 0) { block.before(el); return }
  const w = document.createTreeWalker(block, NodeFilter.SHOW_TEXT)
  let n: Text | null, left = off
  while ((n = w.nextNode() as Text | null)) {
    const len = n.nodeValue!.length
    if (left <= len) {
      let k = left
      const s = n.nodeValue!
      // 退到上一个垂符或空格之后（不把一个词拆开）
      const back = Math.max(s.lastIndexOf(' ', k - 1), s.lastIndexOf('།', k - 1))
      if (back >= 0 && k - back < 60) k = back + 1
      const rest = n.splitText(k)
      rest.before(el)
      return
    }
    left -= len
  }
  block.after(el)
}
