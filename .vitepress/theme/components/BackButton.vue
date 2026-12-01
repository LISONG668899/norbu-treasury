<script setup lang="ts">
// 左下角的返回键（首页以外的页面都有：二级目录以下、经文页、关于我们、收藏等）。
// 在本站里点进来的，就退回上一页；直接打开链接进来的，就回到上一级目录。
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter, withBase } from 'vitepress'
import { useI18n, rootPathOf, localePath } from '../i18n'
import { isTextPath } from '../textmode'

const route = useRoute()
const router = useRouter()
const { t, lang } = useI18n()

const root = computed(() => rootPathOf(route.path).replace(/index\.html$/, '').replace(/\.html$/, '/'))
const show = computed(() => root.value !== '/' && root.value !== '')

// 本次浏览在站内走了几步
const steps = ref(0)
let upward = false   // 刚才是“回到上一级”，不算往前走了一步
watch(() => route.path, (_n, o) => {
  if (o === undefined) return
  if (upward) { upward = false; return }
  steps.value++
})

/** 上一级目录：/a/b/c/ → /a/b/；经文 /t/a/b/c → /a/b/ */
function parent(): string {
  let p = root.value
  if (isTextPath(p)) p = '/' + p.slice(3)
  const parts = p.split('/').filter(Boolean)
  parts.pop()
  return parts.length ? `/${parts.join('/')}/` : '/'
}

function back() {
  if (steps.value > 0 && window.history.length > 1) {
    steps.value -= 2   // 退回会再触发一次路由变化
    window.history.back()
  } else {
    upward = true
    router.go(withBase(localePath(lang.value, parent())))
  }
}
// 只在浏览器里显示（服务器预先生成的网页里不放，避免出现两个按钮）
const ready = ref(false)
onMounted(() => { ready.value = true })
</script>

<template>
  <Teleport to="body">
    <button v-if="ready && show" class="pk-back" type="button" :aria-label="t('back')" :title="t('back')" @click="back">
      <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
        <path d="M14.5 5.5 8 12l6.5 6.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
    </button>
  </Teleport>
</template>
