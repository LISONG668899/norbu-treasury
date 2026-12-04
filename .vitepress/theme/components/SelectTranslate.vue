<script setup lang="ts">
// 选段 AI 翻译：在经文里选中任意文字（电脑用鼠标拖选，手机长按后拖动），松手后出现“AI 翻译”按钮
// （手机在页眉下方正中，电脑在选区上方）→ 点一下，选区自动扩到前后完整的句子，
// 译文窗口出现在屏幕正中 → 可“收藏译文”“复制”。与藏汉佛教精华网站同一方案。
// 收藏的译文存在本机浏览器，在“收藏”页里查看。
// 后端：functions/api/translate-text.js（Dharmamitra / MITRA 引擎，免费、无需密钥）
import { onBeforeUnmount, onMounted, ref, computed, watch, nextTick } from 'vue'
import { useRoute } from 'vitepress'
import { useI18n, rootPathOf } from '../i18n'
import { isTrSaved, loadSavedTr, toggleTr, trId } from '../saved'

const props = defineProps<{ title: string }>()
const route = useRoute()
const { lang, t } = useI18n()
const target = computed(() => (lang.value === 'bo' ? 'zh' : lang.value))

// 选区下方的小按钮
const btn = ref<{ top: number; left: number } | null>(null)
let picked = ''

// 译文卡片
const card = ref(false)
const source = ref('')
const result = ref('')
const status = ref<'idle' | 'busy' | 'ok' | 'err'>('idle')
const errMsg = ref('')
const copied = ref(false)
const cardLang = ref('zh')
const id = computed(() => trId(rootPathOf(route.path), source.value, cardLang.value))
const saved = computed(() => status.value === 'ok' && isTrSaved(id.value))

// ---------- 自动扩展到完整句子 ----------
// 藏文以 ཤད“།”（及 ༎ ༑ ༔ 等）断句：选区开头往前退到上一个“།”之后，结尾往后进到下一个“།”为止。
// 这样不同读者选同一句，送出的文字完全相同，服务器上存的译文就能共享。
const SHAD = /[\u0F0D-\u0F12\u0F14]/
const BLOCK = 'p, h1, h2, h3, h4, li, blockquote'
let pickedRange: Range | null = null

function blockOf(node: Node, root: Element) {
  const el = (node.nodeType === 1 ? node : node.parentElement) as Element | null
  const b = el?.closest(BLOCK)
  return b && root.contains(b) ? b : null
}
function offsetIn(block: Element, node: Node, off: number) {
  const r = document.createRange()
  r.setStart(block, 0)
  r.setEnd(node, off)
  return r.toString().length
}
function pointAt(block: Element, offset: number): [Node, number] {
  const w = document.createTreeWalker(block, NodeFilter.SHOW_TEXT)
  let n: Node | null
  let left = offset
  let last: Node | null = null
  while ((n = w.nextNode())) {
    const len = (n as Text).data.length
    if (left <= len) return [n, left]
    left -= len
    last = n
  }
  return last ? [last, (last as Text).data.length] : [block, 0]
}
function expand(range: Range, root: Element): Range {
  const sb = blockOf(range.startContainer, root)
  const eb = blockOf(range.endContainer, root)
  if (!sb || !eb) return range
  const st = sb.textContent || ''
  const et = eb.textContent || ''
  let i = offsetIn(sb, range.startContainer, range.startOffset)
  while (i > 0 && !SHAD.test(st[i - 1])) i--
  while (i < st.length && (SHAD.test(st[i]) || /\s/.test(st[i]))) i++   // 跳过句首的“།”和空格
  let j = offsetIn(eb, range.endContainer, range.endOffset)
  if (!(j > 0 && SHAD.test(et[j - 1]))) {
    while (j < et.length && !SHAD.test(et[j])) j++
  }
  while (j < et.length && SHAD.test(et[j])) j++                            // 带上句末的“།”
  const r = document.createRange()
  const [sn, so] = pointAt(sb, i)
  const [en, eo] = pointAt(eb, j)
  r.setStart(sn, so)
  r.setEnd(en, eo)
  return r.collapsed ? range : r
}

// ---------- 按钮何时出现、出现在哪里（与藏汉佛教精华网站同一方案，2026-12-01） ----------
// · 手指或鼠标松开、选区放稳之后才出现；拖动选区两端调整范围时不会误触。
// · 手机：固定在页眉下方正中（选区本身在屏幕顶部时改放底部），不跟着选区走，
//   不压住系统的“复制/全选”菜单、选区两端的拖动柄，也不压住屏幕底部的谷歌翻译面板。
// · 电脑：在选区第一行正上方居中；放不下时放到最后一行下方。
const BTN_H = 40
let pressing = false
let touchMode = false
let raf = 0
const mobile = ref(false)

function headBottom() {
  return (document.querySelector('.pk-sticky') as HTMLElement | null)?.getBoundingClientRect().bottom || 0
}
function bottomH() {
  return parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--bottom-h')) || 0
}
function place(range: Range) {
  const rects = [...range.getClientRects()].filter((r) => r.width || r.height)
  const box = range.getBoundingClientRect()
  const first = rects[0] || box
  const last = rects[rects.length - 1] || box
  if (mobile.value) {
    const topDock = headBottom() + 10
    const top = first.top < topDock + BTN_H + 70
      ? window.innerHeight - bottomH() - BTN_H - 14
      : topDock
    return { top, left: window.innerWidth / 2 }
  }
  let top = first.top - 12 - BTN_H
  if (top < headBottom() + 6) top = last.bottom + 12 + 22
  top = Math.max(8, Math.min(top, window.innerHeight - BTN_H - 8))
  const half = 80
  return { top, left: Math.max(half + 8, Math.min(box.left + box.width / 2, window.innerWidth - half - 8)) }
}

function reset() {
  if (raf) cancelAnimationFrame(raf)
  raf = 0
  btn.value = null
  picked = ''
  pickedRange = null
}
function check() {
  raf = 0
  const sel = window.getSelection()
  const root = document.querySelector('.rz-text')
  if (!sel || sel.isCollapsed || !sel.rangeCount || !root) { if (!mobile.value) reset(); return }
  const range = sel.getRangeAt(0)
  if (!root.contains(range.startContainer) || !root.contains(range.endContainer)) { reset(); return }
  const text = range.toString().replace(/\s+/g, ' ').trim()
  if (text.length < 2 || !/[ཀ-ྼ]/.test(text)) { reset(); return }
  if (card.value || pressing) { btn.value = null; return }
  mobile.value = touchMode || window.matchMedia('(pointer: coarse)').matches || window.innerWidth <= 639
  // 先记下扩成整句后的范围，但不去改动读者正在调整的选区
  let full = range.cloneRange()
  try { full = expand(range, root) } catch {}
  picked = full.toString().replace(/\s+/g, ' ').trim() || text
  pickedRange = full
  btn.value = place(range)
}
const later = () => { if (!raf) raf = requestAnimationFrame(check) }
function onPointerDown(e: PointerEvent) {
  if ((e.target as Element | null)?.closest?.('.pk-mt-btn, .pk-mt-card')) return
  touchMode = e.pointerType === 'touch' || e.pointerType === 'pen'
  pressing = true
  if (touchMode && btn.value) {
    // 手指可能是在拖动选区两端：先不收起，稍后选区真的没了再收起
    setTimeout(() => {
      const sel = window.getSelection()
      if (!sel || sel.isCollapsed) reset()
      else later()
    }, 400)
    return
  }
  reset()
}
function onPointerUp() {
  pressing = false
  setTimeout(later, touchMode ? 260 : 0)   // 等系统把选区和拖动柄放稳再出现
}
function onTouchEnd() {
  touchMode = true
  pressing = false
  setTimeout(later, 260)
}
function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') { reset(); if (card.value) close() }
  else later()
}

// ---------- 翻译 ----------
async function askOnce(text: string): Promise<{ ok?: boolean; text?: string; error?: string }> {
  try {
    const r = await fetch('/api/translate-text', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ path: rootPathOf(route.path), text, lang: cardLang.value })
    })
    const j = await r.json().catch(() => null)
    if (j) return j
    return { ok: false, error: r.status >= 500 ? 'upstream' : 'default' }
  } catch {
    return { ok: false, error: 'network' }
  }
}
const ERRKEY: Record<string, string> = {
  'too-long': 'mtTooLong', 'upstream': 'mtErrBusy', 'not-on-page': 'mtErrMatch',
  'not-found': 'mtErrPage', 'network': 'mtErrNet'
}
async function ask() {
  const text = source.value
  status.value = 'busy'
  const started = Date.now()
  let j = await askOnce(text)
  // 很快就失败的（网络一时断了、服务器忙）自动再试一次
  if (!j.ok && (j.error === 'network' || j.error === 'upstream') && Date.now() - started < 5000 && text === source.value && card.value) {
    await new Promise((res) => setTimeout(res, 350))
    if (text !== source.value || !card.value) return
    j = await askOnce(text)
  }
  if (text !== source.value || !card.value) return
  if (j.ok && j.text) {
    result.value = j.text
    status.value = 'ok'
  } else {
    status.value = 'err'
    errMsg.value = t(ERRKEY[j.error || ''] || 'trFail')
  }
}
async function run() {
  const text = picked
  reset()
  if (!text) return
  // 清掉系统选区，系统菜单就不会盖住译文窗口
  window.getSelection()?.removeAllRanges()
  source.value = text
  result.value = ''
  copied.value = false
  cardLang.value = target.value
  card.value = true
  if (text.length > 1500) { status.value = 'err'; errMsg.value = t('mtTooLong'); return }
  await ask()
}
function retry() {
  if (card.value && status.value === 'err' && source.value.length <= 1500) ask()
}

function onSave() {
  if (status.value !== 'ok') return
  toggleTr({
    id: id.value,
    path: rootPathOf(route.path),
    title: props.title,
    source: source.value,
    text: result.value,
    lang: cardLang.value
  })
}
async function onCopy() {
  try {
    await navigator.clipboard.writeText(source.value + '\n' + result.value)
    copied.value = true
    setTimeout(() => (copied.value = false), 1600)
  } catch {}
}
function close() { card.value = false; status.value = 'idle'; window.getSelection()?.removeAllRanges() }

onMounted(() => {
  loadSavedTr()
  touchMode = window.matchMedia('(pointer: coarse)').matches
  document.addEventListener('selectionchange', later)
  document.addEventListener('pointerdown', onPointerDown)
  document.addEventListener('pointerup', onPointerUp)
  document.addEventListener('pointercancel', onPointerUp)
  document.addEventListener('touchend', onTouchEnd, { passive: true })
  document.addEventListener('keyup', onKey)
  window.addEventListener('resize', later)
  window.addEventListener('scroll', later, { passive: true })
})
onBeforeUnmount(() => {
  document.removeEventListener('selectionchange', later)
  document.removeEventListener('pointerdown', onPointerDown)
  document.removeEventListener('pointerup', onPointerUp)
  document.removeEventListener('pointercancel', onPointerUp)
  document.removeEventListener('touchend', onTouchEnd)
  document.removeEventListener('keyup', onKey)
  window.removeEventListener('resize', later)
  window.removeEventListener('scroll', later)
  reset()
})
watch(() => route.path, () => { reset(); close() })
</script>

<template>
  <Teleport to="body">
    <!-- “AI 翻译”按钮：手机在页眉下方正中，电脑在选区上方；按下时不让选区消失 -->
    <button
      v-if="btn"
      class="pk-mt-btn"
      :class="{ mobile }"
      type="button"
      :style="{ top: btn.top + 'px', left: btn.left + 'px' }"
      @mousedown.prevent
      @pointerdown.prevent
      @click="run"
    >
      <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
        <path d="M4 5h9M8.5 3v2M6 5c.8 3 3 5.5 6 7M11 5c-.8 3.5-3.5 6.5-7 8" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
        <path d="M12.5 21l4-10 4 10M14 17.5h5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
      <span>{{ t('mtBtn') }}</span>
    </button>

    <!-- 译文卡片 -->
    <div v-if="card" class="pk-mt-card" role="dialog" :aria-label="t('mtBtn')">
      <div class="pk-mt-head">
        <span class="pk-mt-label">{{ t('mtBtn') }}</span>
        <button class="pk-mt-x" type="button" :aria-label="t('clear')" @click="close">
          <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
            <path d="M6 6l12 12M18 6 6 18" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
          </svg>
        </button>
      </div>
      <div class="pk-mt-body">
        <!-- 只显示译文，不再显示所选藏文原文（2026-12-04） -->
        <p v-if="status === 'busy'" class="pk-mt-status">{{ t('mtLoading') }}</p>
        <p v-else-if="status === 'err'" class="pk-mt-status err">
          {{ errMsg }}
          <button v-if="source.length <= 1500" class="pk-btn-sm pk-mt-retry" type="button" @click="retry">{{ t('mtRetry') }}</button>
        </p>
        <p v-else-if="status === 'ok'" class="pk-mt-out" :lang="cardLang === 'en' ? 'en' : cardLang === 'zht' ? 'zh-TW' : 'zh-CN'">{{ result }}</p>
      </div>
      <div v-if="status === 'ok'" class="pk-mt-foot">
        <span class="pk-mt-note">{{ t('mtNote') }}</span>
        <div class="pk-mt-ops">
          <button class="pk-btn-sm" type="button" @click="onCopy">{{ copied ? t('mtCopied') : t('mtCopy') }}</button>
          <button class="pk-btn-sm pk-mt-save" :class="{ on: saved }" type="button" @click="onSave">
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true">
              <path d="M6.25 3.25h11.5v17.5L12 16.5l-5.75 4.25Z" :fill="saved ? 'currentColor' : 'none'" />
            </svg>
            {{ saved ? t('mtSaved') : t('mtSave') }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
