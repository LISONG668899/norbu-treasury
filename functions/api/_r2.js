// ============================================================
// 经文存放在 Cloudflare R2（存储桶 lotustrove-texts，绑定变量名 TEXTS）。各接口共用的小工具。
// R2 里的结构（由 scripts/texts.mjs 生成，GitHub Actions 自动上传）：
//   texts/<文件夹>/<篇名>.json   一篇经文 { title, html }
//   lists/<文件夹>.json          该文件夹里各篇的清单 [{ title, link }]
//   _index/titles.json           全部篇名 [[键名, 篇名], …]，供搜索
// ============================================================

export const json = (obj, status = 200, headers = {}) =>
  new Response(JSON.stringify(obj), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8', ...headers }
  })

/** 键名只允许英文字母、数字、/ _ . -，不能含 .. */
export const okKey = (k) =>
  typeof k === 'string' && k.length > 0 && k.length < 300 && !k.includes('..') && /^[A-Za-z0-9][A-Za-z0-9/_.-]*$/.test(k)

export async function getJson(env, key) {
  if (!env.TEXTS) return null
  const obj = await env.TEXTS.get(key)
  if (!obj) return null
  try { return await obj.json() } catch { return null }
}

/** 一篇经文：{ title, html }，没有则 null */
export const getText = (env, k) => (okKey(k) ? getJson(env, `texts/${k}.json`) : null)
