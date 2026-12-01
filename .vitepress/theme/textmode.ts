// ============================================================
// 经文（存放在 Cloudflare R2）的网址统一以 /t/ 开头，例如 /t/chos-byung/ka/pad-dkar-chos-byung
// 这些网址在网站里没有对应的页面文件：服务器（functions/t/[[path]].js）从 R2 取出正文，
// 浏览器里由 TextReader.vue 显示。这里放两边共用的小工具。
// ============================================================
import { ref } from 'vue'

export const TEXT_PREFIX = '/t/'
/** 是否经文网址（R2 正文） */
export const isTextPath = (p: string) => p.startsWith(TEXT_PREFIX)
/** /t/a/b → a/b（R2 里的键名） */
export const textKey = (p: string) => decodeURI(p).slice(TEXT_PREFIX.length).replace(/(\.html)?\/?$/, '')
/** 当前经文的标题（TextReader 取到正文后填入，页眉“收藏”等用） */
export const textTitle = ref('')
