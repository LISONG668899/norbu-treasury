// 藏文朗读：把藏文变成 MMS 模型的输入编号（与 transformers 的 VitsTokenizer 一致）
// · 不在词表里的字符（“།”、数字、拉丁字母、换行等）一律丢掉；normalize 时先试小写
// · 丢掉之后首尾的空格去掉（Python 分词器也如此）
// · add_blank：每个字符前后插入空白编号
export function tokenize(text, meta) {
  const v = meta.vocab
  let kept = ''
  for (const ch of text) {
    if (ch in v) kept += ch
    else if (meta.normalize && ch.toLowerCase() in v) kept += ch.toLowerCase()
  }
  const ids = []
  for (const ch of kept.trim()) ids.push(v[ch])
  if (!meta.add_blank) return ids
  const pad = meta.pad_id ?? 0
  const out = [pad]
  for (const x of ids) out.push(x, pad)
  return out
}
