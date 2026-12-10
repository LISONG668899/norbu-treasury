<script setup lang="ts">
// 经文阅读页：网址 /t/<文件夹>/<篇名>，正文存放在 Cloudflare R2（lotustrove-texts 存储桶）。
// · 直接打开网址时，服务器已把正文嵌在网页里（#pk-text-data），不必再请求；
// · 在网站里点进来时，向 /api/text 取正文。
// 外观与原来的经文页相同：正文放在 .rz-text 里，页眉显示“翻译”“收藏”按钮。
import { nextTick, onMounted, ref, watch } from 'vue'
import { highlight } from '../search-engine.js'
import { useRoute } from 'vitepress'
import { useI18n } from '../i18n'
import { isTextPath, textKey, textTitle } from '../textmode'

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
  if (hl) nextTick(() => {
    marks.value = highlight(body.value!, hl)
    if (marks.value.length && !location.hash) jump(0)
  })
}
function jump(i: number) {
  const n = marks.value.length
  if (!n) return
  if (cur.value >= 0) marks.value[cur.value]?.classList.remove('is-cur')
  cur.value = (i + n) % n
  const m = marks.value[cur.value]
  m.classList.add('is-cur')
  m.scrollIntoView({ block: 'center', behavior: cur.value === 0 && i === 0 ? 'auto' : 'smooth' })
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
    const r = await fetch(`/api/text?k=${encodeURIComponent(key)}`)
    if (r.status === 404) { state.value = 'missing'; return }
    if (!r.ok) throw new Error(String(r.status))
    const d = (await r.json()) as Doc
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
    <div v-if="marks.length" class="pk-hl-nav" role="toolbar">
      <button type="button" :aria-label="t('hlPrev')" :title="t('hlPrev')" @click="jump(cur - 1)">‹</button>
      <span class="pk-hl-pos">{{ cur + 1 }} / {{ marks.length }}</span>
      <button type="button" :aria-label="t('hlNext')" :title="t('hlNext')" @click="jump(cur + 1)">›</button>
      <button type="button" class="pk-hl-x" :aria-label="t('hlClose')" :title="t('hlClose')" @click="clearHl">×</button>
    </div>
    <p v-else-if="state === 'load'" class="pk-empty pk-reader-wait">{{ t('loading') }}</p>
    <p v-else-if="state === 'missing'" class="pk-empty">{{ t('textMissing') }}</p>
    <p v-else class="pk-empty">{{ t('textError') }}</p>
  </div>
</template>
