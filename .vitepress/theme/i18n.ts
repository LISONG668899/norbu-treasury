// ============================================================
// 界面多语言（翻译网站结构：按钮、导航、提示语、目录名称；经文正文永远只用藏文）
// ------------------------------------------------------------
// 用 VitePress 自带的多语言网址：
//   /           藏文（根目录，经文页面只放在这里）
//   /zh/        简体中文      /zh-hant/  繁體中文      /en/  English
// /zh/ 等目录由 scripts/gen-locales.mjs 在构建时根据藏文目录页自动生成，不必手写。
// 经文页只有一份（藏文网址），其按钮语言跟随读者上次选择的语言（存在本机浏览器）。
// 页面上不混排：选哪种语言，界面和目录就只显示哪种文字；经文正文永远是藏文。
// 目录的译名写在藏文页 frontmatter：页面标题用 title_i18n，目录条目用每项的 i18n。
// ============================================================
import { computed, ref } from 'vue'
import { isTextPath } from './textmode'
import { useData, useRoute } from 'vitepress'

export const LANGS = [
  { code: 'bo', label: 'བོད་ཡིག', prefix: '/' },
  { code: 'zh', label: '简体中文', prefix: '/zh/' },
  { code: 'zht', label: '繁體中文', prefix: '/zh-hant/' },
  { code: 'en', label: 'English', prefix: '/en/' }
] as const

export type Lang = (typeof LANGS)[number]['code']

const KEY = 'pk-lang'
/** 读者上次选择的语言（只用于经文页的按钮语言） */
export const pref = ref<Lang>('bo')

export function loadPref() {
  try {
    const v = localStorage.getItem(KEY) as Lang | null
    if (v && LANGS.some((l) => l.code === v)) pref.value = v
  } catch {}
}
export function setPref(v: Lang) {
  pref.value = v
  try { localStorage.setItem(KEY, v) } catch {}
}

/** 网址所属语言；根目录返回 null */
export function localeOf(path: string): Lang | null {
  for (const l of LANGS) if (l.code !== 'bo' && path.startsWith(l.prefix)) return l.code
  return null
}
/** 去掉语言前缀，得到对应的藏文网址 */
export function rootPathOf(path: string): string {
  // R2 经文网址统一不带 .html（站内点进来时 VitePress 会自动加上）
  if (isTextPath(path)) return path.replace(/\.html$/, '')
  const l = localeOf(path)
  if (!l) return path
  const pre = LANGS.find((x) => x.code === l)!.prefix
  return '/' + path.slice(pre.length)
}
/** 某页面在指定语言下的网址 */
export function localePath(lang: Lang, rootPath: string): string {
  const pre = LANGS.find((x) => x.code === lang)!.prefix
  return pre + rootPath.replace(/^\//, '')
}

const UI: Record<string, Record<Lang, string>> = {
  translate:   { bo: 'ཡིག་སྒྱུར།', zh: '翻译', zht: '翻譯', en: 'Translate' },
  translateOff:{ bo: 'ཡིག་སྒྱུར་འཇོག', zh: '关闭翻译', zht: '關閉翻譯', en: 'Hide translation' },
  trBtn:       { bo: 'སྒྱུར།', zh: '译', zht: '譯', en: 'Tr.' },
  trLoading:   { bo: 'སྒྱུར་བཞིན་པ།…', zh: '翻译中……', zht: '翻譯中……', en: 'Translating…' },
  trNote:      { bo: 'AI ཡིག་སྒྱུར། དཔྱད་གཞི་ཙམ།', zh: 'AI 翻译 · 仅供参考', zht: 'AI 翻譯 · 僅供參考', en: 'AI translation · for reference only' },
  trOff:       { bo: 'ཡིག་སྒྱུར་ད་དུང་སྤྱོད་མི་ཐུབ།', zh: '翻译功能尚未开通', zht: '翻譯功能尚未開通', en: 'Translation is not available yet' },
  trLimit:     { bo: 'དེ་རིང་གི་ཚད་ཟིན་སོང་།', zh: '今日翻译额度已用完，请明天再试', zht: '今日翻譯額度已用完，請明天再試', en: 'Daily translation limit reached — please try tomorrow' },
  trFail:      { bo: 'སྒྱུར་མ་ཐུབ།', zh: '翻译失败，请稍后再试', zht: '翻譯失敗，請稍後再試', en: 'Translation failed — please try again later' },
  search:      { bo: 'དཔེ་ཆ་འཚོལ་གནས།', zh: '全文搜索', zht: '全文搜尋', en: 'Search' },
  tone:        { bo: 'ཁ་དོག', zh: '色调', zht: '色調', en: 'Theme' },
  language:    { bo: 'སྐད་ཡིག', zh: '语言', zht: '語言', en: 'Language' },
  about:       { bo: 'ང་ཚོའི་སྐོར།', zh: '关于我们', zht: '關於我們', en: 'About' },
  home:        { bo: 'མདུན་ངོས།', zh: '首页', zht: '首頁', en: 'Home' },
  dictionary:  { bo: 'ཚིག་མཛོད།', zh: '词典', zht: '詞典', en: 'Dictionary' },
  siteName:    { bo: 'པད་མ་དཀར་པོའི་རིག་མཛོད།', zh: '白莲花智慧宝藏', zht: '白蓮花智慧寶藏', en: 'Lotus Wisdom Trove' },
  saved:       { bo: 'ཉར་ཚགས།', zh: '收藏', zht: '收藏', en: 'Saved' },
  message:     { bo: 'བསམ་འཆར།', zh: '留言', zht: '留言', en: 'Message' },
  searchBtn:   { bo: 'འཚོལ།', zh: '搜索', zht: '搜尋', en: 'Search' },
  searchHint:  { bo: 'འཚོལ།', zh: '搜索', zht: '搜尋', en: 'Search' },   // 搜索框左侧的提示字：简短
  searching:   { bo: 'འཚོལ་བཞིན་པ། …', zh: '正在搜索…', zht: '正在搜尋…', en: 'Searching…' },
  noResult:    { bo: 'འཚོལ་འབྲས་མ་རྙེད།', zh: '没有找到', zht: '沒有找到', en: 'No results' },
  // 书签（reading.ts）：读者手动放，回来时回到书签处
  bookmark:    { bo: 'ཀློག་རྟགས།', zh: '书签', zht: '書籤', en: 'Bookmark' },
  bmAdd:       { bo: 'ཀློག་རྟགས་འདིར་འཇོག', zh: '在这里放书签', zht: '在這裡放書籤', en: 'Bookmark this spot' },
  bmPlaced:    { bo: 'ཀློག་རྟགས་བཞག་ཟིན།', zh: '书签已放好', zht: '書籤已放好', en: 'Bookmark placed' },
  bmBack:      { bo: 'ཀློག་རྟགས།', zh: '回到书签', zht: '回到書籤', en: 'At bookmark' },
  bmTop:       { bo: 'ཐོག་མ་ནས་ཀློག', zh: '从头读', zht: '從頭讀', en: 'Start from the top' },
  bmGo:        { bo: 'ཀློག་མཚམས་ལ་འཇུག', zh: '回到书签', zht: '回到書籤', en: 'Go to bookmark' },
  bmMove:      { bo: 'ཀློག་རྟགས་འདིར་སྤོ།', zh: '书签移到这里', zht: '書籤移到這裡', en: 'Move bookmark here' },
  bmDel:       { bo: 'ཀློག་རྟགས་གསུབ།', zh: '删除书签', zht: '刪除書籤', en: 'Remove bookmark' },
  bmDelShort:  { bo: 'གསུབ།', zh: '删除', zht: '刪除', en: 'Remove' },
  bmRemoved:   { bo: 'ཀློག་རྟགས་བསུབས་ཟིན།', zh: '书签已删除', zht: '書籤已刪除', en: 'Bookmark removed' },
  bookmarks:   { bo: 'ཀློག་རྟགས།', zh: '书签', zht: '書籤', en: 'Bookmarks' },
  bmPct:       { bo: '{p}% སར།', zh: '在全篇 {p}% 处', zht: '在全篇 {p}% 處', en: 'at {p}%' },
  close:       { bo: 'ཁ་རྒྱག', zh: '关闭', zht: '關閉', en: 'Close' },
  // 全文检索（search/ 页与搜索框）。{m} = 出现次数，{n} = 篇数
  ftRow:       { bo: 'དྲ་ཚིགས་ཡོངས། ཐེངས་ {m} · དཔེ་ཆ་ {n}', zh: '全站：{m} 处 · {n} 篇', zht: '全站：{m} 處 · {n} 篇', en: 'Whole site: {m} hits in {n} texts' },
  ftRowIn:     { bo: '{s} ཐེངས་ {m} · དཔེ་ཆ་ {n}', zh: '{s}：{m} 处 · {n} 篇', zht: '{s}：{m} 處 · {n} 篇', en: '{s}: {m} hits in {n} texts' },
  ftTotal:     { bo: 'ཡིག་ཆ་ཡོངས་ནས་ཐེངས་ {m} རྙེད། དཔེ་ཆ་ {n} ནང་དུ་ཡོད།', zh: '全站共 {m} 处，见于 {n} 篇', zht: '全站共 {m} 處，見於 {n} 篇', en: '{m} occurrences in {n} texts' },
  ftScoped:    { bo: 'འདེམས་ཁོངས་ནང་ཐེངས་ {m} རྙེད། དཔེ་ཆ་ {n} ནང་དུ་ཡོད།', zh: '所选范围内共 {m} 处，见于 {n} 篇', zht: '所選範圍內共 {m} 處，見於 {n} 篇', en: '{m} occurrences in {n} texts within the selected scope' },
  ftTimes:     { bo: 'ཐེངས་ {n}', zh: '{n} 处', zht: '{n} 處', en: '{n}×' },
  ftHint:      { bo: 'གོང་གི་འཚོལ་སྒྲོམ་དུ་བོད་ཡིག་གི་ཚིག་འབྲི་རོགས།', zh: '在上方搜索框输入藏文关键词', zht: '在上方搜尋框輸入藏文關鍵詞', en: 'Type a Tibetan keyword in the search box above' },
  ftMore:      { bo: 'དེ་ལས་མང་བ་སྟོན།', zh: '显示更多', zht: '顯示更多', en: 'Show more' },
  scope:       { bo: 'འཚོལ་ཁོངས།', zh: '搜索范围', zht: '搜尋範圍', en: 'Scope' },
  scopeAll:    { bo: 'ཚང་མ།', zh: '全部', zht: '全部', en: 'Everything' },
  scopeSome:   { bo: '{n} བདམས།', zh: '已选 {n} 项', zht: '已選 {n} 項', en: '{n} selected' },
  scopeSelAll: { bo: 'ཚང་མ་འདེམས།', zh: '全选', zht: '全選', en: 'Select all' },
  scopeNone:   { bo: 'གང་ཡང་མི་འདེམས།', zh: '全不选', zht: '全不選', en: 'Select none' },
  scopeDone:   { bo: 'ཚར།', zh: '完成', zht: '完成', en: 'Done' },
  scopeEmpty:  { bo: 'འཚོལ་ཁོངས་གང་ཡང་མ་བདམས།', zh: '还没有选任何范围', zht: '還沒有選任何範圍', en: 'Nothing is selected' },
  hlClose:     { bo: 'མཚོན་རྟགས་སྦས།', zh: '取消标记', zht: '取消標記', en: 'Clear highlights' },
  hlPrev:      { bo: 'སྔ་མ།', zh: '上一处', zht: '上一處', en: 'Previous' },
  hlNext:      { bo: 'རྗེས་མ།', zh: '下一处', zht: '下一處', en: 'Next' },
  clear:       { bo: 'གསལ་བ།', zh: '清除', zht: '清除', en: 'Clear' },
  empty:       { bo: 'ཡིག་ཆ་རྗེས་སུ་འགོད་རྒྱུ།', zh: '内容即将上线', zht: '內容即將上線', en: 'Coming soon' },
  loading:     { bo: 'ཁ་ཕྱེ་བཞིན་པ། …', zh: '正在打开…', zht: '正在打開…', en: 'Opening…' },
  textMissing: { bo: 'ཡིག་ཆ་འདི་རྙེད་མ་སོང་།', zh: '没有找到这篇文章', zht: '沒有找到這篇文章', en: 'This text was not found' },
  textError:   { bo: 'ཁ་ཕྱེ་མ་ཐུབ། ཡང་བསྐྱར་ཚོད་ལྟ་གནང་རོགས།', zh: '打开失败，请稍后再试', zht: '打開失敗，請稍後再試', en: 'Could not open. Please try again later.' },
  save:        { bo: 'ཉར་ཚགས།', zh: '收藏', zht: '收藏', en: 'Save' },
  unsave:      { bo: 'ཉར་ཟིན།', zh: '已收藏', zht: '已收藏', en: 'Saved' },
  unsaveTip:   { bo: 'ཉར་ཚགས་ལས་ཕྱིར་འདོན།', zh: '再点一下取消收藏', zht: '再點一下取消收藏', en: 'Tap again to remove' },
  back:        { bo: 'ཕྱིར་ལོག', zh: '返回', zht: '返回', en: 'Back' },
  fontSize:    { bo: 'ཡིག་གཟུགས་ཆེ་ཆུང་།', zh: '字号', zht: '字號', en: 'Text size' },
  fontBig:     { bo: 'ཆེ་རུ་གཏོང་།', zh: '放大', zht: '放大', en: 'Larger' },
  fontSmall:   { bo: 'ཆུང་རུ་གཏོང་།', zh: '缩小', zht: '縮小', en: 'Smaller' },
  savedTitle:  { bo: 'ཉར་ཚགས་བྱས་པའི་དཔེ་ཆ།', zh: '我的收藏', zht: '我的收藏', en: 'My saved texts' },
  mtBtn:       { bo: 'AI ཡིག་སྒྱུར།', zh: 'AI 翻译', zht: 'AI 翻譯', en: 'AI translation' },
  mtLoading:   { bo: 'སྒྱུར་བཞིན་པ། …', zh: '正在翻译……（长句可能要几十秒，请稍候）', zht: '正在翻譯……（長句可能要幾十秒，請稍候）', en: 'Translating… (long passages may take a few dozen seconds)' },
  mtNote:      { bo: 'AI ཡིག་སྒྱུར། དཔྱད་གཞི་ཙམ། · Dharmamitra / MITRA', zh: 'AI 翻译，仅供参考 · 译文由 Dharmamitra / MITRA 提供', zht: 'AI 翻譯，僅供參考 · 譯文由 Dharmamitra / MITRA 提供', en: 'AI translation, for reference only · by Dharmamitra / MITRA' },
  mtSave:      { bo: 'ཡིག་སྒྱུར་ཉར་ཚགས།', zh: '收藏译文', zht: '收藏譯文', en: 'Save translation' },
  mtSaved:     { bo: 'ཉར་ཚགས་བྱས་ཟིན།', zh: '已收藏', zht: '已收藏', en: 'Saved' },
  mtCopy:      { bo: 'འདྲ་བཤུས།', zh: '复制', zht: '複製', en: 'Copy' },
  mtCopied:    { bo: 'འདྲ་བཤུས་ཟིན།', zh: '已复制', zht: '已複製', en: 'Copied' },
  mtRetry:     { bo: 'ཡང་བསྐྱར་ཚོད་ལྟ།', zh: '再试一次', zht: '再試一次', en: 'Try again' },
  mtErrBusy:   { bo: 'ཡིག་སྒྱུར་ཞབས་ཞུ་བྲེལ་བའམ་ལན་མི་འདུག ཅུང་ཙམ་ནས་ཡང་བསྐྱར་ཚོད་ལྟ་གནང་རོགས།', zh: '翻译服务（MITRA）这会儿忙或没有回应，请稍后再试', zht: '翻譯服務（MITRA）這會兒忙或沒有回應，請稍後再試', en: 'The translation service (MITRA) is busy or not responding — please try again shortly' },
  mtErrMatch:  { bo: 'གདམ་པའི་ཡི་གེ་མ་དཔེ་དང་མི་མཐུན། ཡང་བསྐྱར་གདམ་རོགས།', zh: '所选文字和原文核对不上，请重新选取后再试', zht: '所選文字和原文核對不上，請重新選取後再試', en: 'The selection does not match the text — please select again' },
  mtErrPage:   { bo: 'ཤོག་ངོས་འདིའི་མ་དཔེ་མ་རྙེད། ཤོག་ངོས་བསྐྱར་དུ་ཁ་ཕྱེ་རོགས།', zh: '找不到这一页的原文，请刷新页面后再试', zht: '找不到這一頁的原文，請重新整理頁面後再試', en: 'The text of this page was not found — please reload and try again' },
  mtErrNet:    { bo: 'དྲ་རྒྱ་ཆད་འདུག དྲ་རྒྱ་ལ་བལྟས་ནས་ཡང་བསྐྱར་ཚོད་ལྟ་གནང་རོགས།', zh: '网络连接中断了，请检查网络后再试', zht: '網路連線中斷了，請檢查網路後再試', en: 'The network connection was lost — please check it and try again' },
  mtTooLong:   { bo: 'ཡི་གེ་མང་དྲགས། ཉུང་དུ་གཏོང་རོགས།', zh: '选得太长了，请少选一些（1500 字符以内）', zht: '選得太長了，請少選一些（1500 字元以內）', en: 'Selection too long — please choose less (max 1500 characters)' },
  savedTr:     { bo: 'ཉར་ཚགས་བྱས་པའི་ཡིག་སྒྱུར།', zh: '收藏的译文', zht: '收藏的譯文', en: 'Saved translations' },
  savedTexts:  { bo: 'ཉར་ཚགས་བྱས་པའི་དཔེ་ཆ།', zh: '收藏的经典', zht: '收藏的經典', en: 'Saved texts' },
  savedNone:   { bo: 'ད་དུང་ཉར་ཚགས་བྱས་པ་མེད།', zh: '还没有收藏的经典', zht: '還沒有收藏的經典', en: 'Nothing saved yet' },
  savedNote:   {
    bo: 'ཉར་ཚགས་འདི་ཁྱེད་ཀྱི་བརྡ་འཕྲིན་ཡོ་བྱད་འདིའི་ནང་ཁོ་ནར་ཉར་ཡོད། ང་ཚོས་ཀློག་པ་པོའི་ཆ་འཕྲིན་གང་ཡང་མི་སྡུད། མ་བརླག་པའི་ཆེད་དུ་ཕྱིར་འདྲེན་བྱེད་རོགས།',
    zh: '收藏只保存在您这台设备的浏览器里，本站不收集任何读者信息。换设备或清除浏览器数据后收藏会消失，请记得导出留存。', zht: '收藏只保存在您這台裝置的瀏覽器裡，本站不收集任何讀者資訊。換裝置或清除瀏覽器資料後收藏會消失，請記得導出留存。',
    en: 'Saved items stay in this browser on this device only. We collect no reader data. They are lost if you switch devices or clear browser data, so export a copy to keep.'
  },
  savedHow:    {
    bo: 'དཔེ་ཆ་ཀློག་སྐབས་ལག་མཛུབ་བམ་ཙི་གུས་ཚིག་ཚན་ཞིག་བདམས་ན་“AI ཡིག་སྒྱུར།”ཞེས་པའི་མཐེབ་གནོན་ཞིག་ཐོན་ཡོང་། ཡིག་སྒྱུར་ཐོན་རྗེས་“ཡིག་སྒྱུར་ཉར་ཚགས།”ལ་མནན་ན། ཚིག་ཚན་དེ་དང་ཡིག་སྒྱུར་གཉིས་ཀ་འདིར་ཉར་ཚགས་བྱེད་ཐུབ། དཔེ་ཆའི་ཤོག་ངོས་སྟེང་གི་“ཉར་ཚགས་སུ་འཇུག”ལ་མནན་ན་དཔེ་ཆ་ཧྲིལ་པོ་ཉར་ཚགས་བྱེད་ཐུབ། ཀློག་བཞིན་པའི་སར་ཀློག་རྟགས་འཇོག་ན། གཡས་ཕྱོགས་འོག་གི་ཀློག་རྟགས་མཐེབ་གནོན་ལ་མནན། དཔེ་ཆ་དེ་ཡང་བསྐྱར་ཁ་ཕྱེ་དུས་ཀློག་རྟགས་ཡོད་སར་ཐད་ཀར་ལོག',
    zh: '阅读经文时，用手指或鼠标选中一段藏文，会出现“AI 翻译”按钮；译文出来后点“收藏译文”，这一段原文和译文就会一起收进这里。在经文页面点“收藏”，可以收藏整部经典。想记住读到哪里，就点右下角的书签按钮，书签就放在屏幕中间那一段的开头，除非您删除，一直留在那里；再打开这部经文时，会直接回到书签处。收藏、书签都由您自己决定，本站不会自动记录。',
    zht: '閱讀經文時，用手指或滑鼠選中一段藏文，會出現“AI 翻譯”按鈕；譯文出來後點“收藏譯文”，這一段原文和譯文就會一起收進這裡。在經文頁面點“收藏”，可以收藏整部經典。想記住讀到哪裡，就點右下角的書籤按鈕，書籤就放在屏幕中間那一段的開頭，除非您刪除，一直留在那裡；再打開這部經文時，會直接回到書籤處。收藏、書籤都由您自己決定，本站不會自動記錄。',
    en: 'While reading, select a passage of Tibetan with your finger or mouse and an “AI translation” button appears; once the translation shows, tap “Save translation” and the passage and its translation are kept here together. Tap “Save” on a text page to keep the whole text. To mark your place, tap the bookmark button at the bottom right — it marks the paragraph in the middle of the screen and stays there until you remove it; when you open that text again it goes straight back to your bookmark. Saving and bookmarks are entirely up to you — nothing is recorded automatically.'
  },
  exportAll:   { bo: 'ཕྱིར་འདྲེན།', zh: '导出全部', zht: '導出全部', en: 'Export all' },
  expPdf:      { bo: 'པར་འདེབས་སམ་ PDF', zh: '打印或存为 PDF', zht: '列印或存為 PDF', en: 'Print or save as PDF' },
  expWord:     { bo: 'Word ཡིག་ཆ་ཕབ་ལེན།', zh: '下载 Word 文档', zht: '下載 Word 文檔', en: 'Download Word document' },
  expTxt:      { bo: 'ཡིག་རྐྱང་ཕབ་ལེན།', zh: '下载纯文本', zht: '下載純文本', en: 'Download plain text' },
  resume:      { bo: 'མུ་མཐུད་དུ་ཀློག', zh: '继续阅读', zht: '繼續閱讀', en: 'Continue reading' },
  remove:      { bo: 'ཕྱིར་འདོན།', zh: '移除', zht: '移除', en: 'Remove' },
  msgTitle:    { bo: 'དོ་དམ་པར་བསམ་འཆར་འབུལ་བ།', zh: '给管理员留言', zht: '給管理員留言', en: 'Message the editors' },
  msgText:     { bo: 'བསམ་འཆར་འདིར་འབྲི།', zh: '请写下您的留言', zht: '請寫下您的留言', en: 'Write your message here' },
  msgContact:  {
    bo: 'འབྲེལ་གཏུག་བྱ་ཐབས།（དགོས་མཁོ་མེད།）',
    zh: '联系方式（可不填）', zht: '聯絡方式（可不填）',
    en: 'Contact (optional)'
  },
  msgSend:     { bo: 'འབུལ།', zh: '发送', zht: '發送', en: 'Send' },
  msgSending:  { bo: 'འབུལ་བཞིན་པ།…', zh: '发送中……', zht: '發送中……', en: 'Sending…' },
  msgOk:       { bo: 'བསམ་འཆར་འབྱོར་སོང་། ཐུགས་རྗེ་ཆེ།', zh: '已收到，谢谢！', zht: '已收到，謝謝！', en: 'Received — thank you!' },
  msgFail:     { bo: 'འབུལ་མ་ཐུབ། ཡང་བསྐྱར་ཚོད་ལྟ་གནང་རོགས།', zh: '发送失败，请稍后再试', zht: '發送失敗，請稍後再試', en: 'Could not send. Please try again later.' },
  msgNote:     {
    bo: 'ང་ཚོས་ཁྱེད་ཀྱི་མིང་དང་ IP སོགས་ཉར་ཚགས་མི་བྱེད།\nཁྱེད་ཀྱིས་རང་མོས་ཀྱིས་བྲིས་པའི་འབྲེལ་གཏུག་བྱ་ཐབས་ཙམ་བསམ་འཆར་དང་མཉམ་དུ་ཉར།',
    zh: '本站不记录您的姓名、IP 等任何个人信息\n只有您自愿填写的联系方式会随留言保存', zht: '本站不記錄您的姓名、IP 等任何個人資訊\n只有您自願填寫的聯絡方式會隨留言保存',
    en: 'We do not record your name, IP address or any other personal data\nOnly the contact details you choose to give are kept with your message'
  }
}

/** 取某语言的译名：繁体缺时用简体；藏文或缺译名时返回空 */
export function pick(i18n: Partial<Record<Lang, string>> | undefined, l: Lang): string {
  if (!i18n || l === 'bo') return ''
  if (l === 'zht') return i18n.zht || i18n.zh || ''
  return i18n[l] || ''
}

/** 在组件里使用：const { lang, t, name } = useI18n()
 *  name(藏文, 译名表)：藏文界面显示藏文；其他语言显示该语言译名（没有译名就显示藏文）。
 *  每次只显示一种文字，不混排。 */
export function useI18n() {
  const route = useRoute()
  const { frontmatter } = useData()
  const lang = computed<Lang>(() => {
    const l = localeOf(route.path)
    if (l) return l
    return frontmatter.value.text === true || isTextPath(route.path) ? pref.value : 'bo'
  })
  const t = (key: string, vars?: Record<string, string | number>) => {
    const e = UI[key]
    let s = e ? e[lang.value] || e.bo : key
    // 藏文界面里的数字用藏文数字
    const num = (v: string | number) => (lang.value === 'bo' ? String(v).replace(/\d/g, (d) => '༠༡༢༣༤༥༦༧༨༩'[+d]) : String(v))
    if (vars) for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, k === 's' ? String(v) : num(v))
    return s
  }
  const name = (bo: string, i18n?: Partial<Record<Lang, string>>) => pick(i18n, lang.value) || bo
  return { lang, t, name }
}
