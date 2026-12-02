<script setup lang="ts">
// 右上角导航（页眉里）：留言 · 色调 · 语言。图标下方一律显示文字，任何设备都一样。
// 主页 · 收藏 · 词典 · 关于我们 在页面最底部（FootNav.vue）。2026-12-02 调整
import { computed } from 'vue'
import { useData, useRoute, withBase } from 'vitepress'
import { useI18n, localePath, rootPathOf, type Lang } from '../i18n'
import LangMenu from './LangMenu.vue'

const emit = defineEmits<{ (e: 'lang', v: Lang): void }>()
const { isDark } = useData()
const route = useRoute()
const { lang, t } = useI18n()
const here = computed(() => rootPathOf(route.path))
const on = (p: string) => (p === '/' ? here.value === '/' : here.value.startsWith(p))
const link = (p: string) => withBase(localePath(lang.value, p))
function toggleTone() { isDark.value = !isDark.value }
</script>

<template>
  <nav class="pk-nav" :aria-label="t('tone')">
    <a class="pk-nav-btn" :class="{ on: on('/message') }" :href="link('/message/')" :title="t('message')" :aria-label="t('message')">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <!-- 留言图标：圆形对话气泡（管理员提供，2026-11-18） -->
        <path d="M21 10.75c0 4.28-4.03 7.75-9 7.75a10.4 10.4 0 0 1-3.1-.46L5 21l.35-4.85A7.2 7.2 0 0 1 3 10.75C3 6.47 7.03 3 12 3s9 3.47 9 7.75Z" />
        <!-- 三个实心圆点：填充色随旁边按钮（currentColor） -->
        <circle cx="8.5" cy="10.75" r="1" fill="currentColor" stroke="none" />
        <circle cx="12" cy="10.75" r="1" fill="currentColor" stroke="none" />
        <circle cx="15.5" cy="10.75" r="1" fill="currentColor" stroke="none" />
      </svg>
      <span>{{ t('message') }}</span>
    </a>
    <button class="pk-nav-btn pk-tone" type="button" :title="t('tone')" :aria-label="t('tone')" @click="toggleTone">
      <svg class="ic-sun" viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="12" cy="12" r="4.5" fill="currentColor" />
        <g stroke="currentColor" stroke-width="1.7" stroke-linecap="round">
          <path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8" />
        </g>
      </svg>
      <svg class="ic-moon" viewBox="0 0 24 24" aria-hidden="true">
        <path fill="currentColor" d="M20.7 14.6A8.5 8.5 0 0 1 9.4 3.3a8.5 8.5 0 1 0 11.3 11.3z" />
      </svg>
      <span>{{ t('tone') }}</span>
    </button>
    <LangMenu :lang="lang" :label="t('language')" @pick="(v) => emit('lang', v)" />
  </nav>
</template>
