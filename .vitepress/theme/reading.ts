// ============================================================
// 书签（不注册、不上传，只存在读者自己的浏览器里）：读者自己在读到的地方放书签，再打开这一篇时回到书签处。
// 不再自动记录读过的经文——放不放书签、放在哪里，由读者决定。每篇只有一枚书签，放在屏幕视觉中心那一段的开头；除非读者自己删除，一直留在原处。
// 记的是“第几段、段里第几个字”，不是滚动比例——换了字号、换了屏幕宽窄，仍能回到同一处。
// 每条：{ path, title, para, off, pct: 书签大约在全篇百分之几, at: 放书签的时间 }
// “收藏”页的“书签”一栏、目录里经名旁的小书签都从这里来。
// ============================================================
import { ref } from 'vue'
import { movedPath } from './saved'

export interface Bookmark {
  path: string
  title: string
  para: number
  off: number
  pct: number
  at: number
}

const KEY = 'pk-bookmarks'
export const bookmarks = ref<Bookmark[]>([])
/** 当前打开的这一篇有没有书签（右下角按钮用） */
export const hereHasBookmark = ref(false)

export function loadBookmarks() {
  try {
    const raw = localStorage.getItem(KEY)
    bookmarks.value = raw ? JSON.parse(raw) : []
    if (bookmarks.value.some((x) => movedPath(x.path) !== x.path)) {
      bookmarks.value = bookmarks.value.map((x) => ({ ...x, path: movedPath(x.path) }))
      persist()
    }
  } catch {
    bookmarks.value = []
  }
  // 旧版自动记下的“读到哪里”（pk-reading）不再使用，清掉
  try { localStorage.removeItem('pk-reading') } catch {}
}
function persist() {
  try { localStorage.setItem(KEY, JSON.stringify(bookmarks.value)) } catch {}
}
export const getBookmark = (path: string) => bookmarks.value.find((r) => r.path === path)

export function setBookmark(path: string, title: string, para: number, off: number, pct: number) {
  const old = getBookmark(path)
  const rest = bookmarks.value.filter((r) => r.path !== path)
  bookmarks.value = [{ path, title: title || old?.title || '', para, off, pct, at: Date.now() }, ...rest]
  persist()
}
export function removeBookmark(path: string) {
  bookmarks.value = bookmarks.value.filter((r) => r.path !== path)
  persist()
}

/** 书签符号：一片菩提叶（public/img/leaf.webp：绿叶照片；leaf-line.webp：线描，按钮上“还没放书签”时用） */
export const BM_SVG = (size = 22, outline = false) =>
  `<img src="/img/${outline ? 'leaf-line' : 'leaf'}.webp" width="${Math.round(size * 0.72)}" height="${size}" alt="" aria-hidden="true" draggable="false" style="display:block">`

// ---------- 正文里的“段落”：.rz-text 下一层的块（标题、段落、偈颂、页码栏等） ----------
export function blocksOf(root: HTMLElement): HTMLElement[] {
  return Array.from(root.children).filter((e) => !(e as HTMLElement).classList.contains('pk-bm-mark')) as HTMLElement[]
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
  // 书签符号本身不算字数（它没有文字，这里只是保险）
  b.querySelectorAll('.pk-bm-mark').forEach((m) => { if (pre.intersectsNode(m)) n -= (m.textContent || '').length })
  return [i, Math.max(0, n)]
}
/** 在段落里第 off 个字的位置（往前退到最近的断句处）插入标记元素 */
export function insertAt(block: HTMLElement, off: number, el: HTMLElement) {
  if (off <= 0) { block.prepend(el); return }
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

/** 屏幕视觉中心（页眉以下可见区域的正中）所在的那一段的序号；书签就放在这一段的开头 */
export function centerPara(root: HTMLElement, headerH: number): number {
  const bs = blocksOf(root)
  const y = headerH + (window.innerHeight - headerH) / 2
  let best = 0, bd = Infinity
  for (let i = 0; i < bs.length; i++) {
    const r = bs[i].getBoundingClientRect()
    if (r.height === 0) continue
    if (r.top <= y && r.bottom >= y) return i
    const d = Math.min(Math.abs(r.top - y), Math.abs(r.bottom - y))
    if (d < bd) { bd = d; best = i }
    if (r.top > y) break
  }
  return best
}
