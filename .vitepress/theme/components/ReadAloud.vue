<script setup lang="ts">
// ============================================================
// 经文页的藏文朗读（右下角字号按钮左边的悬浮按钮）
// · 模型：Meta MMS 康区藏语（facebook/mms-tts-khg），在读者本机合成，不经服务器；
//   第一次点朗读时下载模型（约 73 MB：声码器保持原精度，其余 8 位量化——浏览器里这样最快），以后存在浏览器里直接用。合成在后台线程 /tts/bo-worker.js。
// · 从屏幕上正在看的那一段念起；按“།”切成短句，边念边准备后两句；正在念的句子淡淡标出。
// · 点一下暂停，再点继续；旁边的方块按钮停止。离开本页自动停止。
// ============================================================
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vitepress'
import { useI18n } from '../i18n'

const { t } = useI18n()
const route = useRoute()
const ready = ref(false)
const status = ref<'idle' | 'loading' | 'playing' | 'paused'>('idle')
const pct = ref(0)
const note = ref('')

// 极短的无声 WAV：点按钮当下先播一下，iPhone 才允许之后自动接着播
const SILENT = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA='

interface Seg { el: HTMLElement; start: number; end: number; text: string }
let worker: Worker | null = null
let player: HTMLAudioElement | null = null
let segs: Seg[] = []
let cur = 0
let gen = 0
const pending = new Map<number, { resolve: (u: string) => void; reject: (e: any) => void }>()
const clips = new Map<number, Promise<string>>()
let noteTimer: any = null

function flash(s: string) {
  note.value = s
  clearTimeout(noteTimer)
  noteTimer = setTimeout(() => (note.value = ''), 4000)
}

function getWorker() {
  if (worker) return worker
  worker = new Worker('/tts/bo-worker.js', { type: 'module' })
  worker.onmessage = (e) => {
    const m = e.data || {}
    if (m.type === 'progress') {
      if (m.total) pct.value = Math.min(99, Math.round((m.loaded / m.total) * 100))
    } else if (m.type === 'audio') {
      const p = pending.get(m.id)
      pending.delete(m.id)
      p?.resolve(URL.createObjectURL(new Blob([m.wav], { type: 'audio/wav' })))
    } else if (m.type === 'error') {
      if (m.id != null) {
        const p = pending.get(m.id)
        pending.delete(m.id)
        p?.reject(new Error(m.message))
      } else fail()
    }
  }
  worker.onerror = () => fail()
  return worker
}

// ---------- 切句 ----------
const TIB = /[ཀ-ྼ]/
function splitText(s: string): [number, number][] {
  // 先按“།”（连同其后的空格）切开，太短的并到下一句，太长的在音节点“་”处再切
  const raw: [number, number][] = []
  const re = /།[།\s༄༅༔༑]*/g
  let last = 0
  let m: RegExpExecArray | null
  while ((m = re.exec(s))) {
    raw.push([last, m.index + m[0].length])
    last = m.index + m[0].length
  }
  if (last < s.length) raw.push([last, s.length])
  const out: [number, number][] = []
  let a = -1
  for (const [x, y] of raw) {
    if (a < 0) a = x
    if (y - a >= 24) { out.push([a, y]); a = -1 }
  }
  if (a >= 0) {
    if (out.length && s.length - a < 12) out[out.length - 1][1] = s.length
    else out.push([a, s.length])
  }
  const res: [number, number][] = []
  for (let [x, y] of out) {
    while (y - x > 160) {
      let cut = s.lastIndexOf('་', x + 140)
      if (cut <= x + 40) cut = x + 140
      res.push([x, cut + 1])
      x = cut + 1
    }
    res.push([x, y])
  }
  return res.filter(([x, y]) => TIB.test(s.slice(x, y)))
}

function collect(): Seg[] {
  const root = document.querySelector('.pk-reader .rz-text')
  if (!root) return []
  const list: Seg[] = []
  root.querySelectorAll<HTMLElement>('h1, h2, h3, p.bo').forEach((el) => {
    const s = el.textContent || ''
    if (!TIB.test(s)) return
    for (const [a, b] of splitText(s)) list.push({ el, start: a, end: b, text: s.slice(a, b) })
  })
  return list
}

/** 从屏幕上看到的第一段开始 */
function firstVisible(): number {
  const top = (document.querySelector('.pk-textbar') as HTMLElement | null)?.getBoundingClientRect().bottom ?? 0
  for (let i = 0; i < segs.length; i++) {
    const r = segs[i].el.getBoundingClientRect()
    if (r.bottom > top + 8) return i
  }
  return 0
}

// ---------- 标出正在念的句子 ----------
const HL = 'pk-tts'
function rangeOf(seg: Seg): Range | null {
  const r = document.createRange()
  const w = document.createTreeWalker(seg.el, NodeFilter.SHOW_TEXT)
  let pos = 0
  let started = false
  let n: Node | null
  while ((n = w.nextNode())) {
    const len = n.nodeValue?.length || 0
    if (!started && seg.start < pos + len) { r.setStart(n, seg.start - pos); started = true }
    if (started && seg.end <= pos + len) { r.setEnd(n, seg.end - pos); return r }
    pos += len
  }
  return started ? r : null
}
let lastEl: HTMLElement | null = null
function mark(seg: Seg | null) {
  const H = (globalThis as any).Highlight
  const reg = (globalThis as any).CSS?.highlights
  if (lastEl && lastEl !== seg?.el) lastEl.classList.remove('pk-tts-cur')
  if (H && reg) {
    reg.delete(HL)
    const r = seg && rangeOf(seg)
    if (r) reg.set(HL, new H(r))
  } else if (seg) seg.el.classList.add('pk-tts-cur')
  if (seg && seg.el !== lastEl) {
    const b = seg.el.getBoundingClientRect()
    if (b.top < 80 || b.top > innerHeight * 0.75) seg.el.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }
  lastEl = seg?.el || null
}

// ---------- 合成与播放 ----------
function clip(i: number): Promise<string> {
  let p = clips.get(i)
  if (!p) {
    const id = gen * 1e6 + i
    p = new Promise<string>((resolve, reject) => {
      pending.set(id, { resolve, reject })
      getWorker().postMessage({ type: 'synth', id, text: segs[i].text })
    })
    p.catch(() => {})
    clips.set(i, p)
  }
  return p
}

function dropClips(keepFrom = Infinity) {
  for (const [i, p] of clips) {
    if (i < keepFrom - 1 || keepFrom === Infinity) {
      p.then((u) => URL.revokeObjectURL(u)).catch(() => {})
      clips.delete(i)
    }
  }
}

async function playFrom(i: number) {
  const g = gen
  if (i >= segs.length) return stop()
  cur = i
  for (let k = i + 1; k <= i + 2 && k < segs.length; k++) clip(k)
  let url: string
  try {
    url = await clip(i)
  } catch {
    if (g !== gen) return
    flash(t('ttsError'))
    return stop()
  }
  if (g !== gen) return
  dropClips(i)
  status.value = status.value === 'paused' ? 'paused' : 'playing'
  mark(segs[i])
  player!.src = url
  player!.onended = () => { if (g === gen) playFrom(i + 1) }
  if (status.value === 'playing') player!.play().catch(() => { if (g === gen) status.value = 'paused' })
}

function start() {
  segs = collect()
  if (!segs.length) return
  player = player || new Audio()
  // 在点按的当下先播一段无声，解开手机浏览器的自动播放限制
  player.src = SILENT
  player.play().catch(() => {})
  gen++
  status.value = 'loading'
  pct.value = 0
  const i = firstVisible()
  // 第一句切短一些（在音节点“་”处），能更快开口
  const f = segs[i]
  if (f.text.length > 48) {
    const parts: Seg[] = []
    let a = f.start
    while (f.end - a > 48) {
      let cut = f.el.textContent!.lastIndexOf('་', a + 36)
      if (cut <= a + 12) cut = a + 36
      parts.push({ el: f.el, start: a, end: cut + 1, text: f.el.textContent!.slice(a, cut + 1) })
      a = cut + 1
      if (parts.length === 1) break
    }
    parts.push({ el: f.el, start: a, end: f.end, text: f.el.textContent!.slice(a, f.end) })
    segs.splice(i, 1, ...parts)
  }
  getWorker().postMessage({ type: 'init' })
  playFrom(i)
}

function stop() {
  gen++
  worker?.postMessage({ type: 'cancel' })
  for (const p of pending.values()) p.reject(new Error('stop'))
  pending.clear()
  dropClips()
  if (player) { player.onended = null; player.pause(); player.removeAttribute('src') }
  mark(null)
  status.value = 'idle'
}

function fail() {
  if (status.value === 'idle') return
  flash(t('ttsError'))
  stop()
}

function toggle() {
  if (status.value === 'idle') return start()
  if (status.value === 'loading') return
  if (status.value === 'playing') {
    player?.pause()
    status.value = 'paused'
  } else {
    status.value = 'playing'
    player?.play().catch(() => (status.value = 'paused'))
  }
}

watch(() => route.path, () => { if (status.value !== 'idle') stop() })
onMounted(() => { ready.value = true })
onUnmounted(() => {
  stop()
  worker?.terminate()
  worker = null
})
</script>

<template>
  <Teleport to="body">
    <div v-if="ready" class="pk-tts" :class="status">
      <span v-if="note" class="pk-tts-note">{{ note }}</span>
      <button v-if="status !== 'idle'" class="pk-tts-btn pk-tts-stop" type="button" :aria-label="t('ttsStop')" :title="t('ttsStop')" @click="stop">
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><rect x="6.5" y="6.5" width="11" height="11" rx="1.5" fill="currentColor" /></svg>
      </button>
      <button
        class="pk-tts-btn pk-tts-main"
        type="button"
        :aria-label="status === 'playing' ? t('ttsPause') : status === 'loading' ? t('ttsLoading') : t('ttsRead')"
        :title="status === 'playing' ? t('ttsPause') : status === 'loading' ? t('ttsLoading') : t('ttsRead')"
        @click="toggle"
      >
        <template v-if="status === 'loading'">
          <svg class="pk-tts-ring" viewBox="0 0 44 44" width="44" height="44" aria-hidden="true">
            <circle cx="22" cy="22" r="19" fill="none" stroke="currentColor" stroke-opacity=".18" stroke-width="2.5" />
            <circle cx="22" cy="22" r="19" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"
              :stroke-dasharray="`${Math.max(6, pct) * 1.194} 200`" transform="rotate(-90 22 22)" />
          </svg>
          <span class="pk-tts-pct">{{ pct ? pct + '%' : '' }}</span>
        </template>
        <svg v-else-if="status === 'playing'" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
          <path d="M8 5.5v13M16 5.5v13" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" />
        </svg>
        <svg v-else viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <path d="M4 9.5h3.2L11.5 5.5v13L7.2 14.5H4z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" />
          <path d="M15 9a4.2 4.2 0 0 1 0 6M17.6 6.6a7.6 7.6 0 0 1 0 10.8" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
        </svg>
      </button>
    </div>
  </Teleport>
</template>
