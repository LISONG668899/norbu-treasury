<script setup lang="ts">
// 经文阅读页：网址 /t/<文件夹>/<篇名>，正文存放在 Cloudflare R2（lotustrove-texts 存储桶）。
// · 直接打开网址时，服务器已把正文嵌在网页里（#pk-text-data），不必再请求；
// · 在网站里点进来时，向 /api/text 取正文。
// 外观与原来的经文页相同：正文放在 .rz-text 里，页眉显示“翻译”“收藏”按钮。
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { blocksOf, getReading, insertAt, loadReading, setReading, topPos } from '../reading'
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
    placeLastRead(!hl)
  })
}

// ---------- 读到哪里（不论收藏与否都记，见 reading.ts） ----------
// · 正文里在上次读到的那一段前面插一条细线“上次读到这里”
// · 打开时底部浮出“接着上次读 · 读到 xx%”，点一下就到；从“收藏 / 最近阅读”点“继续阅读”（#resume）进来则直接到
// · 一边读一边记（停下滚动约 1 秒记一次）
const resumeAsk = ref<{ pct: number } | null>(null)
let lastEl: HTMLElement | null = null
const here = () => rootPathOf(route.path)   // 与收藏用同一种写法
const headerH = () => (document.querySelector('.pk-sticky') as HTMLElement | null)?.getBoundingClientRect().bottom || 0
function placeLastRead(ask: boolean) {
  resumeAsk.value = null
  lastEl = null
  loadReading()
  const r = getReading(here())
  const root = body.value
  if (!r || !root) return
  const bs = blocksOf(root)
  let i = r.para
  if (i < 0) i = Math.round((r.pct / 100) * (bs.length - 1))   // 旧记录只有百分比
  const off = r.para >= 0 ? r.off || 0 : 0
  if (i < 0 || i >= bs.length || (i === 0 && off === 0) || r.pct >= 100) return   // 还在开头或已读完：不必提示
  // 段落开头：整行一条细线；段落中间：正文里插一枚小书签
  const mk = document.createElement(off > 0 ? 'span' : 'div')
  mk.className = off > 0 ? 'pk-lastread-in' : 'pk-lastread'
  mk.setAttribute('role', 'note')
  mk.innerHTML = `<span>${t('lastHere')}</span>`
  insertAt(bs[i], off, mk)
  lastEl = mk
  if (location.hash === '#resume') { const go = () => toLast('auto'); const f = (document as any).fonts; f?.ready ? f.ready.then(go) : setTimeout(go, 200) }
  else if (ask) { resumeAsk.value = { pct: r.pct }; clearTimeout(askTimer); askTimer = window.setTimeout(() => (resumeAsk.value = null), 12000) }
}
let askTimer: number | undefined
function toLast(_behavior: ScrollBehavior = 'smooth') {
  resumeAsk.value = null
  if (!lastEl) return
  const el = lastEl
  const go = (b: ScrollBehavior) => window.scrollTo({ top: Math.max(0, el.getBoundingClientRect().top + window.scrollY - headerH() - 12), behavior: b })
  // 段落只在快看到时才排版（content-visibility），远处的位置是估计的：直接跳，再连对几次
  go('auto')
  const fix = (n: number) => requestAnimationFrame(() => requestAnimationFrame(() => {
    if (Math.abs(el.getBoundingClientRect().top - headerH() - 12) > 24 && n > 1) { go('auto'); fix(n - 1) }
  }))
  fix(4)
}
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
let saveTimer: number | undefined
function onScroll() {
  if (state.value !== 'ok' || !body.value) return
  // 往下读了一屏，就不再打扰
  if (resumeAsk.value && window.scrollY > window.innerHeight) resumeAsk.value = null
  clearTimeout(saveTimer)
  saveTimer = window.setTimeout(() => {
    if (!body.value) return
    const max = document.documentElement.scrollHeight - window.innerHeight
    // 滚到底（手机上工具栏伸缩会差几十像素）：算读完
    const pct = max <= 48 || max - window.scrollY <= 48 ? 100 : Math.round((window.scrollY / max) * 100)
    const [para, off] = topPos(body.value, headerH())
    setReading(here(), textTitle.value, para, off, Math.max(0, Math.min(100, pct)))
  }, 900)
}
onMounted(() => window.addEventListener('scroll', onScroll, { passive: true }))
onBeforeUnmount(() => { window.removeEventListener('scroll', onScroll); clearTimeout(saveTimer); clearTimeout(askTimer) })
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
    <div v-else-if="resumeAsk" class="pk-resume-ask" role="status">
      <button type="button" class="pk-resume-go" @click="toLast()">
        <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true"><path d="M7 3h10a1 1 0 0 1 1 1v17l-6-4-6 4V4a1 1 0 0 1 1-1z" fill="currentColor" /></svg>
        <span>{{ t('resumeAsk', { p: resumeAsk.pct }) }}</span>
      </button>
      <button type="button" class="pk-resume-x" :aria-label="t('close')" @click="resumeAsk = null">×</button>
    </div>
  </div>
</template>
