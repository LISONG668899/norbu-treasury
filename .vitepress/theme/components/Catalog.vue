<script setup lang="ts">
import { loadReading, reading, readPct } from '../reading'
// 目录：内容写在各页 frontmatter 的 catalog 里，不必改代码。
//
//   catalog:
//     style: list     # list = 长条按钮；grid = 两列按钮；shrine = 经龛（函号）
//     items:
//       - title: བཀའ་དང་བསྟན་བཅོས་ཀྱི་སྐོར།
//         link: /ka-bstan/
//         i18n: { zh: 佛语与论著, zht: 佛語與論著, en: "The Buddha's Word and Treatises" }
//
// 显示：只有首页目录随语言显示一种文字；从第二层开始一律藏文，切换语言不改变。
//
// 经龛（函号）的自动规则：
//   · 只显示“已有文章”的函；没有文章的函自动隐藏
//   · 只有一函有文章：不显示经龛，直接列出这一函的文章
//   · 两函以上：显示经龛，每行 4 个；
//       总数 2–4 个 → 一行居中
//       最后一行剩 1 个 → 居中；剩 2 个 → 一左一右；剩 3 个 → 左、中、右
import { computed, onMounted, ref, watch } from 'vue'
import { useData, useRoute, withBase } from 'vitepress'
import { useI18n, localeOf, localePath, rootPathOf } from '../i18n'
import { data as pages } from '../catalog.data.mts'

interface Item { title: string; link?: string; i18n?: Record<string, string> }

const { frontmatter } = useData()
const route = useRoute()
const { lang, t, name: tr } = useI18n()
const isHome = computed(() => rootPathOf(route.path).replace(/index\.html$/, '') === '/')
// 首页各类随语言显示；下一层只有写了 i18n 的条目（如各部文集名）才随语言显示，其余一律藏文
const name = (bo: string, i18n?: Record<string, string>) => (isHome.value || i18n ? tr(bo, i18n) : bo)
const cat = computed(() => frontmatter.value.catalog || {})
const items = computed<Item[]>(() => cat.value.items || [])
const style = computed(() => cat.value.style || 'list')

// 链接对应的藏文页面信息
const info = (link?: string) => (link ? pages[rootPathOf(link)] : undefined)
const hasContent = (link?: string) => {
  const p = info(link)
  return !!p && (p.text || !!p.texts || (p.items || []).some((x) => x.link))
}

// 文章清单存放在 R2（catalog.texts: 文件夹）：打开页面时向 /api/list 取
const remote = ref<Record<string, Item[]>>({})
async function fetchList(dir?: string) {
  if (!dir || remote.value[dir]) return
  try {
    const r = await fetch(`/api/list?d=${encodeURIComponent(dir)}`)
    const items = r.ok ? ((await r.json()) as Item[]) : []
    remote.value = { ...remote.value, [dir]: items }
  } catch {
    remote.value = { ...remote.value, [dir]: [] }
  }
}

// 经龛：只保留有内容的函
const volumes = computed(() => items.value.filter((it) => hasContent(it.link)))

// 只有一函：直接列出该函的文章（链接按当前语言网址处理；经文页始终是藏文网址）
const singleList = computed<Item[]>(() => {
  if (style.value !== 'shrine' || volumes.value.length !== 1) return []
  const p = info(volumes.value[0].link)
  if (p?.texts) return remote.value[p.texts] || []
  const loc = localeOf(route.path)
  return (p?.items || []).map((x) => {
    if (!x.link || !loc) return x
    const target = pages[x.link]
    return target?.text ? x : { ...x, link: localePath(loc, x.link) }
  })
})

// 经龛排列：8 列网格，每个经龛占 2 列，用起始列控制位置
const placed = computed(() => {
  const v = volumes.value
  const n = v.length
  const cols: number[] = []
  if (n <= 4) {
    const starts: Record<number, number[]> = { 1: [4], 2: [3, 5], 3: [2, 4, 6], 4: [1, 3, 5, 7] }
    cols.push(...(starts[n] || []))
  } else {
    const full = n - (n % 4 || 4)
    for (let i = 0; i < full; i++) cols.push([1, 3, 5, 7][i % 4])
    const r = n - full
    const last: Record<number, number[]> = { 1: [4], 2: [1, 7], 3: [1, 4, 7], 4: [1, 3, 5, 7] }
    cols.push(...last[r])
  }
  return v.map((it, i) => ({ it, col: cols[i] }))
})

// 内容未定时先画空框：catalog.slots = 框的总数（已有条目算在内；style: list 单列，grid 两列），框里不写字
const slots = computed(() => Number(cat.value.slots) || 0)
const ownTexts = computed(() => (cat.value.texts ? String(cat.value.texts) : ''))
const listItems = computed(() => {
  if (style.value === 'shrine') return singleList.value
  if (ownTexts.value) return remote.value[ownTexts.value] || []
  return items.value
})
// 清单还在路上时不显示“内容即将上线”
const waiting = computed(() => {
  if (ownTexts.value) return !remote.value[ownTexts.value]
  if (style.value === 'shrine' && volumes.value.length === 1) {
    const d = info(volumes.value[0].link)?.texts
    return !!d && !remote.value[d]
  }
  return false
})
function loadRemote() {
  if (ownTexts.value) fetchList(ownTexts.value)
  if (style.value === 'shrine' && volumes.value.length === 1) fetchList(info(volumes.value[0].link)?.texts)
}
onMounted(loadRemote)
watch(() => route.path, loadRemote)
const showShrines = computed(() => style.value === 'shrine' && volumes.value.length >= 2)

// 阅读进度（reading.ts）：清单里读过的经文显示一条细进度线
const readMap = ref<Map<string, number>>(new Map())
onMounted(() => { loadReading(); readMap.value = new Map(reading.value.map((r) => [r.path, Math.max(3, readPct(r))])) })
const readPctOf = (link: string) => readMap.value.get(link.replace(/\.html$/, '')) || 0
</script>

<template>
  <div class="pk-catalog" :class="[`is-${style}`, { 'is-home': isHome }]">
    <div v-if="showShrines" class="pk-shrines">
      <a
        v-for="(p, i) in placed"
        :key="i"
        class="pk-shrine"
        :href="withBase(p.it.link!)"
        :style="{ gridColumn: `${p.col} / span 2` }"
      >
        <!-- 经龛线描（按管理员手绘稿描成矢量，绛红色线条） -->
        <svg viewBox="250 205 980 718" aria-hidden="true">
          <g fill="none" stroke="currentColor" stroke-width="9" stroke-linejoin="miter">
            <path d="M338 213H1140L1219.5 270.5H257.5Z" />
            <rect x="257.5" y="270.5" width="962" height="60" />
            <path d="M316.5 330.5V822M1160.5 330.5V822" />
            <path d="M348.5 330.5V785H1128.5V330.5" />
            <path d="M444.5 330.5V708H1033.5V330.5" />
            <path d="M480.5 330.5V668H996.5V330.5" />
            <rect x="265.5" y="822" width="946" height="93" />
          </g>
        </svg>
        <span class="pk-shrine-letter">{{ p.it.title }}</span>
      </a>
    </div>

    <p v-else-if="waiting" class="pk-empty">{{ t('loading') }}</p>

    <p v-else-if="!listItems.length && !slots" class="pk-empty">{{ t('empty') }}</p>

    <div v-else :class="style === 'grid' ? 'pk-grid' : 'pk-list'">
      <component
        :is="it.link ? 'a' : 'span'"
        v-for="(it, i) in listItems"
        :key="i"
        class="pk-item"
        :class="{ off: !it.link }"
        :href="it.link ? withBase(it.link) : undefined"
      >
        <span class="pk-item-name" :class="{ 'is-bo': /[\u0F00-\u0FFF]/.test(name(it.title, it.i18n)) }">{{ name(it.title, it.i18n) }}</span>
        <!-- 读过的经文：底边一条细进度线（读到的百分比） -->
        <span v-if="it.link && readPctOf(it.link)" class="pk-item-read" :title="t('readPct', { p: readPctOf(it.link) })"><i :style="{ width: readPctOf(it.link) + '%' }"></i></span>
      </component>
      <!-- 内容未定的位置先画空框：catalog.slots = 框的总数（已有的条目算在内），框里不写字 -->
      <span v-for="i in Math.max(0, slots - listItems.length)" :key="'s' + i" class="pk-item is-slot" aria-hidden="true"></span>
    </div>
  </div>
</template>
