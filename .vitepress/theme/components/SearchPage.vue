<script setup lang="ts">
import { prefetchText } from '../text-fetch'
// 全文搜索结果页：/search/?q=关键词&s=范围
// · 顶部一行：全站（或所选范围内）共几处、见于几篇
// · “搜索范围”：按网站目录生成的勾选树（文集 → 函），每项旁边显示该处命中的篇数，没有命中的变淡
// · 结果按出现次数从多到少，全部列出（每次显示 50 篇，可继续展开）；点开文章，关键词有淡淡的底色
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { useRouter, withBase } from 'vitepress'
import { useI18n } from '../i18n'
import { loadDocs, searchAll } from '../search-engine.js'
import { compact, inScope, loadScope, nodeOfKey, pathOf, scopeTree, type ScopeNode } from '../scope'

const { t, name: tr } = useI18n()
const router = useRouter()

const q = ref('')
const busy = ref(false)
const err = ref(false)
const docs = shallowRef<any[]>([])
const all = shallowRef<{ id: number; n: number }[]>([])   // 不限范围的全部结果
const sel = ref<Set<string>>(new Set())
const panel = ref(false)
const open = ref<Set<string>>(new Set())
const shown = ref(50)
const tree = scopeTree()

function readUrl() {
  const u = new URLSearchParams(location.search)
  q.value = (u.get('q') || '').trim()
  sel.value = loadScope()
}
let runId = 0
async function run() {
  const my = ++runId
  shown.value = 50
  err.value = false
  if (!q.value) { all.value = []; return }
  busy.value = true
  try {
    const [d, r] = await Promise.all([loadDocs(), searchAll(q.value)])
    if (my !== runId) return
    docs.value = d || []
    all.value = r.hits
  } catch {
    if (my === runId) err.value = true
  }
  if (my === runId) busy.value = false
}
onMounted(() => { readUrl(); run() })
// 页眉搜索框在本页再次搜索时发出 pk-search；浏览器前进后退时是 popstate
const again = () => { readUrl(); run() }
onMounted(() => { window.addEventListener('pk-search', again); window.addEventListener('popstate', again) })
onBeforeUnmount(() => { window.removeEventListener('pk-search', again); window.removeEventListener('popstate', again) })

// ---------- 范围内的结果 ----------
const keyOf = (id: number) => (docs.value[id] ? docs.value[id][0] : '')
const hits = computed(() => (sel.value.size ? all.value.filter((h) => inScope(sel.value, keyOf(h.id))) : all.value))
const total = computed(() => hits.value.reduce((a, h) => a + h.n, 0))

// 每个文章文件夹命中几篇（勾选树旁边的数字；按全部结果算，方便看出别处还有）
const perFolder = computed(() => {
  const m = new Map<string, number>()
  for (const h of all.value) {
    const n = nodeOfKey(keyOf(h.id))
    const f = n?.leaves[0]
    if (f) m.set(f, (m.get(f) || 0) + 1)
  }
  return m
})
const countOf = (n: ScopeNode) => n.leaves.reduce((a, l) => a + (perFolder.value.get(l) || 0), 0)

// ---------- 勾选 ----------
const state = (n: ScopeNode) => {
  if (!sel.value.size) return 'all'
  const k = n.leaves.filter((l) => sel.value.has(l)).length
  return k === 0 ? 'none' : k === n.leaves.length ? 'all' : 'some'
}
function toggle(n: ScopeNode) {
  // 原来是“全部”（空集合）：先展开成全部勾上，再去掉这一项
  const s = new Set(sel.value.size ? sel.value : tree.leaves)
  const on = state(n) !== 'all'
  for (const l of n.leaves) on ? s.add(l) : s.delete(l)
  setSel(s.size === tree.leaves.length ? new Set() : s)
}
function setSel(s: Set<string>) {
  sel.value = s
  const u = new URL(location.href)
  const c = compact(s)
  if (c) u.searchParams.set('s', c); else u.searchParams.delete('s')
  history.replaceState(history.state, '', u.pathname + u.search)
  shown.value = 50
}
const selectAll = () => setSel(new Set())
const selectNone = () => setSel(new Set(['__none__']))
const isNone = computed(() => sel.value.size === 1 && sel.value.has('__none__'))
const scopeLabel = computed(() => {
  if (!sel.value.size) return t('scopeAll')
  if (isNone.value) return t('scopeEmpty')
  return compact(sel.value).split(',').filter(Boolean).map((id) => label(findNode(id))).join(' · ') || t('scopeSome', { n: sel.value.size })
})
function findNode(id: string, n: ScopeNode = tree): ScopeNode | undefined {
  if (n.id === id) return n
  for (const c of n.children) { const r = findNode(id, c); if (r) return r }
}
const label = (n?: ScopeNode) => (n ? tr(n.title, n.i18n) : '')
function flip(n: ScopeNode) {
  const s = new Set(open.value)
  s.has(n.id) ? s.delete(n.id) : s.add(n.id)
  open.value = s
}

// ---------- 结果 ----------
const crumbs = (id: number) => pathOf(nodeOfKey(keyOf(id))).slice(1).map((n) => n.title).join(' › ')
const href = (id: number) => withBase(`/t/${keyOf(id)}?hl=${encodeURIComponent(q.value)}`)
function go(id: number) { router.go(href(id)) }
</script>

<template>
  <div class="pk-ft">
    <p v-if="!q" class="pk-empty">{{ t('ftHint') }}</p>
    <template v-else>
      <div class="pk-ft-head">
        <p class="pk-ft-sum">
          <span class="pk-ft-q">{{ q }}</span>
          <span v-if="busy">{{ t('searching') }}</span>
          <span v-else-if="err">{{ t('textError') }}</span>
          <span v-else>{{ t(sel.size ? 'ftScoped' : 'ftTotal', { m: total, n: hits.length }) }}</span>
        </p>
        <button class="pk-ft-scope-btn" :class="{ on: panel }" type="button" @click="panel = !panel">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" aria-hidden="true">
            <path d="M4 6h16M7 12h10M10 18h4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
          </svg>
          <span>{{ t('scope') }}：{{ scopeLabel }}</span>
        </button>
      </div>

      <!-- 搜索范围：勾选树 -->
      <div v-if="panel" class="pk-ft-panel">
        <div class="pk-ft-tools">
          <button type="button" @click="selectAll">{{ t('scopeSelAll') }}</button>
          <button type="button" @click="selectNone">{{ t('scopeNone') }}</button>
          <button type="button" class="pk-ft-done" @click="panel = false">{{ t('scopeDone') }}</button>
        </div>
        <ul class="pk-ft-tree">
          <template v-for="n in tree.children" :key="n.id">
            <li>
              <div class="pk-ft-row" :class="{ dim: q && !busy && !countOf(n) }">
                <button v-if="n.children.length" class="pk-ft-arrow" :class="{ open: open.has(n.id) }" type="button" @click="flip(n)">›</button>
                <span v-else class="pk-ft-arrow-sp" />
                <label>
                  <input type="checkbox" :checked="state(n) === 'all'" :indeterminate.prop="state(n) === 'some'" @change="toggle(n)" />
                  <span class="pk-ft-name">{{ label(n) }}</span>
                </label>
                <span v-if="q && !busy && countOf(n)" class="pk-ft-count">{{ countOf(n) }}</span>
              </div>
              <ul v-if="open.has(n.id)">
                <li v-for="c in n.children" :key="c.id">
                  <div class="pk-ft-row" :class="{ dim: q && !busy && !countOf(c) }">
                    <button v-if="c.children.length" class="pk-ft-arrow" :class="{ open: open.has(c.id) }" type="button" @click="flip(c)">›</button>
                    <span v-else class="pk-ft-arrow-sp" />
                    <label>
                      <input type="checkbox" :checked="state(c) === 'all'" :indeterminate.prop="state(c) === 'some'" @change="toggle(c)" />
                      <span class="pk-ft-name">{{ label(c) }}</span>
                    </label>
                    <span v-if="q && !busy && countOf(c)" class="pk-ft-count">{{ countOf(c) }}</span>
                  </div>
                  <ul v-if="open.has(c.id)" class="pk-ft-leaves">
                    <li v-for="v in c.children" :key="v.id">
                      <div class="pk-ft-row" :class="{ dim: q && !busy && !countOf(v) }">
                        <label>
                          <input type="checkbox" :checked="state(v) === 'all'" :indeterminate.prop="state(v) === 'some'" @change="toggle(v)" />
                          <span class="pk-ft-name">{{ label(v) }}</span>
                        </label>
                        <span v-if="q && !busy && countOf(v)" class="pk-ft-count">{{ countOf(v) }}</span>
                      </div>
                    </li>
                  </ul>
                </li>
              </ul>
            </li>
          </template>
        </ul>
      </div>

      <p v-if="!busy && !err && !hits.length" class="pk-empty">{{ t('noResult') }}</p>
      <ol v-else-if="!busy" class="pk-ft-list">
        <li v-for="h in hits.slice(0, shown)" :key="h.id">
          <a class="pk-ft-hit" :href="href(h.id)" @click.prevent="go(h.id)" @pointerdown="prefetchText(keyOf(h.id))" @mouseenter="prefetchText(keyOf(h.id))" @focus="prefetchText(keyOf(h.id))">
            <span class="pk-ft-hit-title">{{ docs[h.id] && docs[h.id][1] }}</span>
            <span class="pk-ft-hit-path">{{ crumbs(h.id) }}</span>
            <span class="pk-ft-hit-n">{{ t('ftTimes', { n: h.n }) }}</span>
          </a>
        </li>
      </ol>
      <button v-if="!busy && hits.length > shown" class="pk-ft-more" type="button" @click="shown += 50">
        {{ t('ftMore') }}（{{ hits.length - shown }}）
      </button>
    </template>
  </div>
</template>
