// 取一篇经文的正文（/api/text）。从搜索结果、目录点下去的那一刻（手指按下、鼠标移上）就先开始取，
// 等阅读页打开时多半已经取到，省下一次往返的等待。同一篇只取一次。
export interface Doc { title: string; html: string }
const pending = new Map<string, Promise<Doc | null>>()

export function fetchText(key: string): Promise<Doc | null> {
  let p = pending.get(key)
  if (!p) {
    p = fetch(`/api/text?k=${encodeURIComponent(key)}`).then(async (r) => {
      if (r.status === 404) return null
      if (!r.ok) throw new Error(String(r.status))
      return (await r.json()) as Doc
    })
    p.catch(() => pending.delete(key))
    pending.set(key, p)
    // 只留最近的几篇，免得占内存
    if (pending.size > 12) pending.delete(pending.keys().next().value!)
  }
  return p
}
export const prefetchText = (key: string) => { fetchText(key).catch(() => {}) }
