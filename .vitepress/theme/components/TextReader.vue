<script setup lang="ts">
// 经文阅读页：网址 /t/<文件夹>/<篇名>，正文存放在 Cloudflare R2（lotustrove-texts 存储桶）。
// · 直接打开网址时，服务器已把正文嵌在网页里（#pk-text-data），不必再请求；
// · 在网站里点进来时，向 /api/text 取正文。
// 外观与原来的经文页相同：正文放在 .rz-text 里，页眉显示“翻译”“收藏”按钮。
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { BM_SVG, blocksOf, getBookmark, hereHasBookmark, insertAt, loadBookmarks, removeBookmark, setBookmark, topPos } from '../reading'
import { highlight } from '../search-engine.js'
import { useRoute } from 'vitepress'
import { rootPathOf, useI18n } from '../i18n'
import { isTextPath, textKey, textTitle } from '../textmode'
import { fetchText } from '../text-fetch'

const route = useRoute()
const { t } = useI18n()
const state = ref<'load' | 'ok' | 'missing' | 'err'>('load')
const html = ref('')

interface Doc { title: string; html: string }
const cache = new Map<string, Doc>()

// 从搜索结果点进来（网址带 ?hl=关键词）：正文里的关键词加淡淡的底色，底部有“上一处 / 下一处”
const body = ref<HTMLElement>()
const marks = ref<HTMLElement[]>([])
const cur = ref(-1)
function show(d: Doc) {
  html.value = d.html
  textTitle.value = d.title
  document.title = `${d.title} | ${t('siteName')}`
  state.value = 'ok'
  marks.value = []
  cur.value = -1
  const hl = new URLSearchParams(location.search).get('hl')
  nextTick(() => {
    if (hl) {
      marks.value = highlight(body.value!, hl)
      if (marks.value.length && !location.hash) jump(0)
    }
    placeBookmark(!hl)
  })
}

// ---------- 书签（读者手动放，见 reading.ts） ----------
// · 右下角“字号”按钮上方的书签按钮：没有书签时，点一下就把书签放在当前屏幕顶部读到的那一行
// · 已有书签时，点按钮弹出：回到书签 / 书签移到这里 / 删除书签
// · 再打开这一篇（不是从搜索结果点进来）就直接回到书签处，底部提示“已回到书签处”，可点“从头读”
// · 正文里书签所在处显示书签符号
const here = () => rootPathOf(route.path)   // 与收藏用同一种写法
const headerH = () => (document.querySelector('.pk-sticky') as HTMLElement | null)?.getBoundingClientRect().bottom || 0
const bmMenu = ref(false)
const toast = ref<'' | 'placed' | 'back' | 'removed'>('')
let toastTimer: number | undefined
function say(k: typeof toast.value, ms = 4000) {
  toast.value = k
  clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => (toast.value = ''), ms)
}
let markEl: HTMLElement | null = null

/** 把书签符号放进正文；返回符号元素 */
function drawMark(): HTMLElement | null {
  markEl?.remove()
  markEl = null
  const r = getBookmark(here())
  hereHasBookmark.value = !!r
  const root = body.value
  if (!r || !root) return null
  const bs = blocksOf(root)
  if (r.para < 0 || r.para >= bs.length) return null
  const mk = document.createElement('span')
  mk.className = 'pk-bm-mark'
  mk.setAttribute('role', 'img')
  mk.setAttribute('aria-label', t('bookmark'))
  mk.innerHTML = BM_SVG(20)
  insertAt(bs[r.para], r.off || 0, mk)
  markEl = mk
  return mk
}
/** 跳到书签处（段落只在快看到时才排版，远处位置是估计的：直接跳，再连对几次） */
function toMark() {
  const el = markEl
  if (!el) return
  const go = () => window.scrollTo({ top: Math.max(0, el.getBoundingClientRect().top + window.scrollY - headerH() - 16), behavior: 'auto' })
  go()
  const fix = (n: number) => requestAnimationFrame(() => requestAnimationFrame(() => {
    if (Math.abs(el.getBoundingClientRect().top - headerH() - 16) > 24 && n > 1) { go(); fix(n - 1) }
  }))
  fix(4)
}
/** 打开一篇时：有书签就画出来；不是从搜索结果来的，就直接回到书签处 */
function placeBookmark(jumpTo: boolean) {
  bmMenu.value = false
  toast.value = ''
  loadBookmarks()
  const mk = drawMark()
  if (!mk || !jumpTo) return
  const f = (document as any).fonts
  const go = () => { toMark(); if (location.hash !== '#bm') say('back', 6000); else history.replaceState(history.state, '', location.pathname + location.search) }
  f?.ready ? f.ready.then(() => requestAnimationFrame(go)) : setTimeout(go, 200)
}
function putHere() {
  const root = body.value
  if (!root) return
  bmMenu.value = false
  markEl?.remove(); markEl = null      // 先拿掉旧符号，免得算字数时受影响
  const [para, off] = topPos(root, headerH())
  const max = document.documentElement.scrollHeight - window.innerHeight
  const pct = max <= 48 ? 100 : Math.max(0, Math.min(100, Math.round((window.scrollY / max) * 100)))
  setBookmark(here(), textTitle.value, para, off, pct)
  drawMark()
  say('placed', 2500)
}
function goBookmark() { bmMenu.value = false; toast.value = ''; toMark() }
function delBookmark() {
  bmMenu.value = false
  removeBookmark(here())
  drawMark()
  say('removed', 2500)
}
function onBmButton() {
  if (state.value !== 'ok') return
  if (!getBookmark(here())) putHere()
  else bmMenu.value = !bmMenu.value
}
function toTop() { toast.value = ''; window.scrollTo({ top: 0, behavior: 'auto' }) }
/** 正文里的“段落”下标、off 在 content-visibility 下照样能算（只看文字，不看排版） */
const ready = ref(false)
onMounted(() => { ready.value = true })
onBeforeUnmount(() => { clearTimeout(toastTimer); hereHasBookmark.value = false })
/** 直接跳到某处后，等两帧再看是否在屏幕中间，偏了就再跳（最多 4 次） */
function centerOn(el: HTMLElement, tries = 4) {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    const r = el.getBoundingClientRect()
    if (Math.abs(r.top + r.height / 2 - window.innerHeight / 2) > 40 && tries > 1) {
      el.scrollIntoView({ block: 'center', behavior: 'auto' })
      centerOn(el, tries - 1)
    }
  }))
}
function jump(i: number) {
  const n = marks.value.length
  if (!n) return
  if (cur.value >= 0) marks.value[cur.value]?.classList.remove('is-cur')
  cur.value = (i + n) % n
  const m = marks.value[cur.value]
  m.classList.add('is-cur')
  // 正文的段落只在快要看到时才排版（content-visibility），远处的位置是估计的：
  // 近处（一屏半以内）平滑滚过去；远处直接跳，再连对几次，直到关键词停在屏幕中间
  const r = m.getBoundingClientRect()
  const near = Math.abs(r.top - window.innerHeight / 2) < window.innerHeight * 1.5 && !(cur.value === 0 && i === 0)
  m.scrollIntoView({ block: 'center', behavior: near ? 'smooth' : 'auto' })
  if (!near) centerOn(m)
}
function clearHl() {
  for (const m of marks.value) m.replaceWith(document.createTextNode(m.textContent || ''))
  marks.value = []
  cur.value = -1
  const u = new URL(location.href)
  u.searchParams.delete('hl')
  history.replaceState(history.state, '', u.pathname + u.search + u.hash)
}

async function load() {
  if (!isTextPath(route.path)) return
  // 站内点进来时网址会被加上 .html，去掉它，让同一篇只有一个网址（收藏、分享都一致）
  if (location.pathname.endsWith('.html')) {
    history.replaceState(history.state, '', location.pathname.slice(0, -5) + location.search + location.hash)
  }
  const key = textKey(route.path)
  if (cache.has(key)) return show(cache.get(key)!)
  state.value = 'load'
  textTitle.value = ''
  // 1) 服务器嵌在网页里的正文
  const el = document.getElementById('pk-text-data')
  if (el && el.dataset.key === key) {
    try {
      const d = JSON.parse(el.textContent || '') as Doc
      el.remove()
      cache.set(key, d)
      return show(d)
    } catch {}
  }
  // 2) 向服务器取
  try {
    const d = await fetchText(key)       // 搜索结果上按下时可能已经开始取了
    if (!d) { state.value = 'missing'; return }
    if (textKey(route.path) !== key) return
    cache.set(key, d)
    show(d)
  } catch {
    state.value = 'err'
  }
}

onMounted(load)
watch(() => route.path, load)
</script>

<template>
  <div class="VPPage pk-reader">
    <div v-if="state === 'ok'" ref="body" class="rz-text" v-html="html"></div>
    <p v-else-if="state === 'load'" class="pk-empty pk-reader-wait">{{ t('loading') }}</p>
    <p v-else-if="state === 'missing'" class="pk-empty">{{ t('textMissing') }}</p>
    <p v-else class="pk-empty">{{ t('textError') }}</p>
    <div v-if="marks.length" class="pk-hl-nav" role="toolbar">
      <button type="button" :aria-label="t('hlPrev')" :title="t('hlPrev')" @click="jump(cur - 1)">‹</button>
      <span class="pk-hl-pos">{{ cur + 1 }} / {{ marks.length }}</span>
      <button type="button" :aria-label="t('hlNext')" :title="t('hlNext')" @click="jump(cur + 1)">›</button>
      <button type="button" class="pk-hl-x" :aria-label="t('hlClose')" :title="t('hlClose')" @click="clearHl">×</button>
    </div>
    <div v-else-if="toast" class="pk-resume-ask" role="status">
      <span class="pk-resume-go pk-bm-toast">
        <span class="pk-bm-ico" v-html="BM_SVG(18)"></span>
        <span>{{ t(toast === 'placed' ? 'bmPlaced' : toast === 'removed' ? 'bmRemoved' : 'bmBack') }}</span>
      </span>
      <button v-if="toast === 'back'" type="button" class="pk-bm-top" @click="toTop">{{ t('bmTop') }}</button>
      <button v-if="toast !== 'back'" type="button" class="pk-resume-x" :aria-label="t('close')" @click="toast = ''">×</button>
    </div>
    <!-- 书签按钮：右下角“字号”按钮的上方 -->
    <Teleport to="body">
      <div v-if="ready && state === 'ok'" class="pk-bm-fab-wrap">
        <div v-if="bmMenu" class="pk-bm-menu" role="menu">
          <button type="button" role="menuitem" @click="goBookmark">{{ t('bmGo') }}</button>
          <button type="button" role="menuitem" @click="putHere">{{ t('bmMove') }}</button>
          <button type="button" role="menuitem" class="pk-bm-del" @click="delBookmark">{{ t('bmDel') }}</button>
        </div>
        <button type="button" class="pk-bm-fab" :class="{ on: hereHasBookmark }" :aria-label="hereHasBookmark ? t('bookmark') : t('bmAdd')" :title="hereHasBookmark ? t('bookmark') : t('bmAdd')" :aria-expanded="bmMenu" @click="onBmButton" v-html="BM_SVG(24)"></button>
      </div>
    </Teleport>
  </div>
</template>
