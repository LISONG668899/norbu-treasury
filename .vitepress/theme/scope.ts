// ============================================================
// 搜索范围：按网站目录自动生成的树（首页各类 → 文集 / 部类 → 函），读者勾选后只在勾选的部分里搜。
// 树的每个“叶子”对应一个 R2 文章文件夹（目录页 frontmatter 的 catalog.texts），文章键名以它开头就算在范围内。
// 默认范围 = 读者打开搜索时所在的那一部分（某一类、某部文集、某一函；在经文页就是这部文集）；网址里带着（?s=…），可以分享。
// ============================================================
import { data as pages } from './catalog.data.mts'

export interface ScopeNode {
  id: string                       // 目录页网址（藏文），例如 /druk-gsung-bum/padma-dkar-po/
  title: string                    // 藏文名
  i18n?: Record<string, string>    // 译名（只有首页各类和写了译名的文集有）
  children: ScopeNode[]
  leaves: string[]                 // 这一节点下所有文章文件夹
  parent?: ScopeNode
}

let tree: ScopeNode | null = null
const byId = new Map<string, ScopeNode>()
const byFolder = new Map<string, ScopeNode>()   // 文章文件夹 → 叶子节点

function build(id: string, title: string, i18n: Record<string, string> | undefined, depth: number, seen: Set<string>): ScopeNode | null {
  const p = pages[id]
  if (!p || seen.has(id) || depth > 6) return null
  seen.add(id)
  const node: ScopeNode = { id, title, i18n, children: [], leaves: [] }
  if (p.texts) node.leaves.push(p.texts)
  for (const it of p.items || []) {
    if (!it.link) continue
    const c = build(it.link, it.title, it.i18n, depth + 1, seen)
    if (c && c.leaves.length) { c.parent = node; node.children.push(c); node.leaves.push(...c.leaves) }
  }
  byId.set(id, node)
  if (p.texts && !node.children.length) byFolder.set(p.texts, node)
  return node
}

export function scopeTree(): ScopeNode {
  if (!tree) tree = build('/', '', undefined, 0, new Set()) || { id: '/', title: '', children: [], leaves: [] }
  return tree
}
export const nodeById = (id: string) => (scopeTree(), byId.get(id))

/** 文章键名 → 它所在的叶子节点（函），由此得到 文集 › 函 的路径 */
export function nodeOfKey(key: string): ScopeNode | undefined {
  scopeTree()
  let dir = key
  while (dir.includes('/')) {
    dir = dir.slice(0, dir.lastIndexOf('/'))
    const n = byFolder.get(dir)
    if (n) return n
  }
  return undefined
}
/** 从首页往下的路径（不含首页本身） */
export function pathOf(n?: ScopeNode): ScopeNode[] {
  const out: ScopeNode[] = []
  for (let x = n; x && x.id !== '/'; x = x.parent) out.unshift(x)
  return out
}

// ---------- 勾选状态：存“勾上的文章文件夹”集合；空集合 = 全部 ----------
// 范围由网址决定（?s=…）：从哪一页搜索，就默认在那一部分里搜（见 SearchInline.vue），不另外记住
export function loadScope(): Set<string> {
  try {
    const u = new URLSearchParams(location.search).get('s')
    if (u) return expand(u.split(','))
  } catch {}
  return new Set()
}
/** 网址里用的简写：只写“整个勾上的最高一层”的目录网址 */
export function compact(sel: Set<string>): string {
  if (!sel.size) return ''
  const out: string[] = []
  const walk = (n: ScopeNode) => {
    if (n.leaves.length && n.leaves.every((l) => sel.has(l))) { out.push(n.id); return }
    n.children.forEach(walk)
  }
  scopeTree().children.forEach(walk)
  return out.join(',')
}
function expand(ids: string[]): Set<string> {
  const s = new Set<string>()
  for (const id of ids) for (const l of nodeById(id)?.leaves || []) s.add(l)
  return s
}
/** 某篇文章是否在范围内 */
export function inScope(sel: Set<string>, key: string): boolean {
  if (!sel.size) return true
  const n = nodeOfKey(key)
  if (n) return n.leaves.some((l) => sel.has(l))
  for (const l of sel) if (key.startsWith(l + '/')) return true
  return false
}

/** 读者当前所在的那一部分（搜索的默认范围）；首页或找不到时为 undefined */
export function contextNode(rootPath: string, textKey?: string): ScopeNode | undefined {
  if (textKey) {
    const p = pathOf(nodeOfKey(textKey))
    return p[1] || p[0]          // 经文页：所在的文集（或部类）
  }
  const id = rootPath.replace(/index(\.html)?$/, '').replace(/\.html$/, '/')
  const n = nodeById(id.endsWith('/') ? id : id + '/')
  return n && n.id !== '/' ? n : undefined
}
