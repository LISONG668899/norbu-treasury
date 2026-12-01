<script setup lang="ts">
// 经文页右下角的悬浮按钮：手动调大、调小正文字号。
// 选好的字号记在本机浏览器里，所有经文页通用。
import { onMounted, ref } from 'vue'
import { useI18n } from '../i18n'

const { t } = useI18n()
const STEPS = [0.8, 0.9, 1, 1.12, 1.25, 1.4, 1.6]
const KEY = 'pk-read-scale'
const idx = ref(2)
const open = ref(false)

function apply() {
  document.documentElement.style.setProperty('--rz-scale', String(STEPS[idx.value]))
  try { localStorage.setItem(KEY, String(STEPS[idx.value])) } catch {}
}
function step(d: number) {
  idx.value = Math.min(STEPS.length - 1, Math.max(0, idx.value + d))
  apply()
}
onMounted(() => {
  let v = 1
  try { v = Number(localStorage.getItem(KEY)) || 1 } catch {}
  const i = STEPS.indexOf(v)
  idx.value = i >= 0 ? i : 2
  apply()
})
// 只在浏览器里显示（服务器预先生成的网页里不放，避免出现两个按钮）
const ready = ref(false)
onMounted(() => { ready.value = true })
</script>

<template>
  <Teleport to="body">
    <div v-if="ready" class="pk-size" :class="{ open }">
      <template v-if="open">
        <button class="pk-size-btn" type="button" :aria-label="t('fontBig')" :disabled="idx === STEPS.length - 1" @click="step(1)">
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M12 5v14M5 12h14" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" /></svg>
        </button>
        <span class="pk-size-val">{{ Math.round(STEPS[idx] * 100) }}%</span>
        <button class="pk-size-btn" type="button" :aria-label="t('fontSmall')" :disabled="idx === 0" @click="step(-1)">
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M5 12h14" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" /></svg>
        </button>
      </template>
      <button class="pk-size-btn pk-size-main" type="button" :aria-label="t('fontSize')" :aria-expanded="open" @click="open = !open">
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <path d="M3 19 8 6l5 13M4.8 14.5h6.4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
          <path d="M14 19l3.5-9 3.5 9M15.2 16h4.6" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </button>
    </div>
  </Teleport>
</template>
