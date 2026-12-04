<script setup lang="ts">
// 页面最底部：金刚杵 + 版权，下面一条色带，放 主页 · 收藏 · 词典 · 关于我们（2026-12-02：主页移到左下，关于我们移到右下，留言移到页眉）。
// 图标下方一律显示文字，任何设备都一样。
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useData, useRoute, withBase } from 'vitepress'
import { isTextPath } from '../textmode'
import { useI18n, localePath, rootPathOf } from '../i18n'

// 金刚杵下的网站名随语言切换（字体见 custom.css 的 .pk-footer-text）
const FOOT: Record<string, string> = { bo: 'པད་མ་དཀར་པོའི་རིག་མཛོད།', zh: '白莲花智慧宝藏', zht: '白蓮花智慧寶藏', en: 'LOTUS WISDOM TROVE' }
const route = useRoute()
const { lang, t } = useI18n()
const here = computed(() => rootPathOf(route.path))
// 经文正文页（text: true 或 R2 上 /t/ 开头的）不显示金刚杵和网站名，把空间留给正文
const { frontmatter } = useData()
const isText = computed(() => frontmatter.value.text === true || isTextPath(route.path))
const on = (p: string) => (p === '/' ? here.value === '/' : here.value.startsWith(p))
const link = (p: string) => withBase(localePath(lang.value, p))

// 底部布局（2026-11-25）：蓝色色带始终固定在屏幕最下方；金刚杵 + 版权用 sticky——
// 内容短时紧跟在内容后面（留出与“搜索栏→目录”相同的间距，不留大片空白），
// 内容长时贴在色带上方固定不动、完整显示。
// 这里量出色带高度写入 --band-h、色带+金刚杵总高写入 --bottom-h，供翻译卡片等定位使用。
const bottom = ref<HTMLElement | null>(null)
let ro: ResizeObserver | undefined
onMounted(() => {
  const set = () => {
    const el = bottom.value
    if (!el) return
    const band = el.querySelector('.pk-band-bottom') as HTMLElement | null
    const foot = el.querySelector('.pk-footer') as HTMLElement | null
    const bh = band ? Math.ceil(band.getBoundingClientRect().height) : 0
    const fh = foot ? Math.ceil(foot.getBoundingClientRect().height) : 0
    document.documentElement.style.setProperty('--band-h', `${bh}px`)
    document.documentElement.style.setProperty('--bottom-h', `${bh + fh}px`)
  }
  set()
  if ('ResizeObserver' in window && bottom.value) {
    ro = new ResizeObserver(set)
    bottom.value.querySelectorAll('.pk-band-bottom, .pk-footer').forEach((el) => ro!.observe(el))
  }
  window.addEventListener('resize', set)
})
onBeforeUnmount(() => ro?.disconnect())
</script>

<template>
  <div ref="bottom" class="pk-bottom">
  <footer v-show="!isText" class="pk-footer">
    <img class="pk-footer-icon" :src="withBase('/logo-vajra.png')" alt="" />
    <div class="pk-footer-text" :class="`ft-${lang}`">© 2026 {{ FOOT[lang] || FOOT.bo }}</div>
  </footer>
  <div class="pk-band pk-band-bottom" :class="`ui-${lang}`">
    <nav class="pk-nav pk-footnav" :aria-label="t('about')">
      <a class="pk-nav-btn" :class="{ on: on('/') }" :href="link('/')" :title="t('home')" :aria-label="t('home')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M3.25 10.25 12 3.5l8.75 6.75M5.5 8.55V19a1.5 1.5 0 0 0 1.5 1.5h3V15a2 2 0 0 1 4 0v5.5h3a1.5 1.5 0 0 0 1.5-1.5V8.55" />
        </svg>
        <span>{{ t('home') }}</span>
      </a>
      <a class="pk-nav-btn" :class="{ on: on('/saved') }" :href="link('/saved/')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M6.25 3.25h11.5v17.5L12 16.5l-5.75 4.25Z" />
        </svg>
        <span>{{ t('saved') }}</span>
      </a>
      <a class="pk-nav-btn" :class="{ on: on('/dictionary') }" :href="link('/dictionary/')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <!-- 词典图标：打开的书（管理员提供，2026-11-18） -->
          <path d="M3.75 4.5C7.1 4.1 9.85 5.05 12 7.15c2.15-2.1 4.9-3.05 8.25-2.65v14.1c-3.35-.4-6.1.55-8.25 2.15-2.15-1.6-4.9-2.55-8.25-2.15ZM12 7.15v13.6" />
        </svg>
        <span>{{ t('dictionary') }}</span>
      </a>
      <a class="pk-nav-btn" :class="{ on: on('/about') }" :href="link('/about/')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="9" cy="7.25" r="3.25" /><path d="M2.75 20v-1.5a6.25 6.25 0 0 1 12.5 0V20ZM16 4.25a3.25 3.25 0 0 1 0 6.5M17.75 13a5.5 5.5 0 0 1 3.5 5.15V20h-3" />
        </svg>
        <span>{{ t('about') }}</span>
      </a>
    </nav>
  </div>
  </div>
</template>
