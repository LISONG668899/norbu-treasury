<script setup lang="ts">
// 藏→汉对照词典（Dharmamitra，CC BY-SA 4.0）。数据在 R2，经 /api/dict 查询（functions/api/dict.js）。
// 与划线 AI 翻译无关，只在“词典”页使用。网址带 ?q= 便于分享、返回。
import { computed, nextTick, onMounted, ref } from 'vue'
import { useI18n } from '../i18n'

const { lang } = useI18n()

const L: Record<string, Record<string, string>> = {
  ph:      { bo: 'བོད་ཡིག་གམ་ Wylie འབྲི།', zh: '输入藏文或威利转写', zht: '輸入藏文或威利轉寫', en: 'Tibetan script or Wylie' },
  go:      { bo: 'འཚོལ།', zh: '查询', zht: '查詢', en: 'Look up' },
  hint:    { bo: 'དཔེར་ན།', zh: '例如：', zht: '例如：', en: 'Try:' },
  rend:    { bo: 'རྒྱ་ཡིག་གི་འགྱུར་ཚིག', zh: '汉译', zht: '漢譯', en: 'Chinese renderings' },
  ex:      { bo: 'དཔེ་བརྗོད།', zh: '例句', zht: '例句', en: 'Examples' },
  more:    { bo: 'དཔེ་བརྗོད་གཞན་ཡང་།', zh: '更多例句', zht: '更多例句', en: 'More examples' },
  rel:     { bo: 'འབྲེལ་ཡོད་ཚིག', zh: '相关词条', zht: '相關詞條', en: 'Related entries' },
  miss:    { bo: 'ཚིག་འདི་མ་རྙེད།', zh: '没有找到这个词', zht: '沒有找到這個詞', en: 'No entry found' },
  loading: { bo: 'འཚོལ་བཞིན་པ། …', zh: '正在查询…', zht: '正在查詢…', en: 'Looking up…' },
  err:     { bo: 'འཚོལ་མ་ཐུབ། ཡང་བསྐྱར་ཚོད་ལྟ་གནང་རོགས།', zh: '查询失败，请稍后再试', zht: '查詢失敗，請稍後再試', en: 'Lookup failed. Please try again.' },
  stats:   { bo: 'ཟུང་སྒྲིག {a} · དཔེ་ཆ {b} · འགྱུར་ཚིག {c}', zh: '对齐 {a} 处 · 见于 {b} 部典籍 · {c} 种汉译', zht: '對齊 {a} 處 · 見於 {b} 部典籍 · {c} 種漢譯', en: '{a} aligned occurrences · {b} texts · {c} renderings' },
  credit:  {
    bo: 'ཚིག་མཛོད་འདི་ Dharmamitra (Sebastian Nehrdich, Kurt Keutzer) ཡིས་བོད་རྒྱའི་དཔེ་ཆ་ཟུང་སྒྲིག་ལས་རང་འགུལ་གྱིས་བསྒྲིགས་པ་ཡིན། ལག་ཞིབ་མ་བྱས་པས་དཔྱད་གཞིར་ཙམ་བཟུང་ནས་དྲངས་པའི་གཞུང་ལ་གཞི་བཅོལ་རོགས།',
    zh: '本词典由 Dharmamitra（Sebastian Nehrdich、Kurt Keutzer）根据藏汉平行经文自动对齐生成，未经人工校订，仅供参考；请以所引经文为准。',
    zht: '本詞典由 Dharmamitra（Sebastian Nehrdich、Kurt Keutzer）根據藏漢平行經文自動對齊生成，未經人工校訂，僅供參考；請以所引經文為準。',
    en: 'Generated automatically by Dharmamitra (Sebastian Nehrdich, Kurt Keutzer) from word alignments in Tibetan–Chinese parallel texts; not checked by hand. Treat entries as pointers and check the cited passages.'
  }
}
const t = (k: string) => L[k][lang.value] || L[k].bo
const EXAMPLES = ['སེམས་ཅན', 'བྱང་ཆུབ་སེམས་དཔའ', 'སྟོང་པ་ཉིད', 'ཡེ་ཤེས', 'sems can']

type Ex = [string, string, string, [string, string][]]
type Entry = {
  q: string; w?: string; y?: string; n?: number[]; r?: [string, number, number][]
  x?: [string, Ex[]][]; h?: string; related: string[]; missing?: boolean
}

const input = ref('')
const GRP = 8                 // 例句先显示前 8 种汉译，其余点“更多例句”
const allEx = ref(false)
const pct = (v: number) => (v >= 1 ? Math.round(v) + '%' : '<1%')
const state = ref<'idle' | 'loading' | 'ok' | 'err'>('idle')
const data = ref<Entry | null>(null)

const stats = computed(() => {
  const n = data.value?.n
  if (!n || n.length < 3) return ''
  return t('stats').replace('{a}', n[0].toLocaleString()).replace('{b}', n[1].toLocaleString()).replace('{c}', n[2].toLocaleString())
})

let seq = 0
async function look(q: string, push = true) {
  q = q.trim()
  if (!q) return
  input.value = q
  const my = ++seq
  state.value = 'loading'
  if (push) {
    const u = new URL(location.href)
    u.searchParams.set('q', q)
    history.pushState(history.state, '', u)
  }
  try {
    const r = await fetch('/api/dict?q=' + encodeURIComponent(q))
    const j = await r.json()
    if (my !== seq) return
    if (!r.ok) throw new Error()
    data.value = j
    allEx.value = false
    state.value = 'ok'
    window.scrollTo({ top: 0 })
  } catch {
    if (my === seq) state.value = 'err'
  }
}

function fromUrl() {
  const q = new URL(location.href).searchParams.get('q') || ''
  if (q) look(q, false)
  else { data.value = null; state.value = 'idle'; input.value = '' }
}

async function jump(i: number) {
  if (i >= GRP && !allEx.value) { allEx.value = true; await nextTick() }
  document.getElementById('pk-dx-' + i)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

onMounted(() => {
  fromUrl()
  window.addEventListener('popstate', fromUrl)
})
</script>

<template>
  <div class="pk-dict">
    <form class="pk-dict-form" @submit.prevent="look(input)">
      <input v-model="input" type="search" :placeholder="t('ph')" autocomplete="off" autocapitalize="off" spellcheck="false" />
      <button type="submit">{{ t('go') }}</button>
    </form>

    <p v-if="state === 'idle'" class="pk-dict-hint">
      {{ t('hint') }}
      <a v-for="w in EXAMPLES" :key="w" href="#" class="pk-dict-chip" @click.prevent="look(w)">{{ w }}</a>
    </p>
    <p v-else-if="state === 'loading'" class="pk-dict-note">{{ t('loading') }}</p>
    <p v-else-if="state === 'err'" class="pk-dict-note">{{ t('err') }}</p>

    <template v-if="state === 'ok' && data">
      <p v-if="data.missing" class="pk-dict-note">{{ t('miss') }}：{{ data.q }}</p>

      <article v-else class="pk-dict-entry">
        <header>
          <h2 class="pk-dict-head">{{ data.w }}</h2>
          <div v-if="data.y" class="pk-dict-wy">{{ data.y }}</div>
          <div v-if="stats" class="pk-dict-stats">{{ stats }}</div>
        </header>

        <!-- 格式无法解析的条目：原样显示 -->
        <div v-if="data.h" class="pk-dict-raw" v-html="data.h"></div>

        <section v-if="data.r && data.r.length">
          <h3>{{ t('rend') }}</h3>
          <ol class="pk-dict-rend">
            <li v-for="(r, i) in data.r" :key="i">
              <a v-if="data.x && i < data.x.length" href="#" @click.prevent="jump(i)" class="pk-dict-zh">{{ r[0] }}</a>
              <span v-else class="pk-dict-zh">{{ r[0] }}</span>
              <span class="pk-dict-cnt">{{ r[1].toLocaleString() }} · {{ pct(r[2]) }}</span>
            </li>
          </ol>
        </section>

        <section v-if="data.x && data.x.length">
          <h3>{{ t('ex') }}</h3>
          <div v-for="(g, i) in allEx ? data.x : data.x.slice(0, GRP)" :key="i" :id="'pk-dx-' + i" class="pk-dict-grp">
            <div class="pk-dict-grp-h">{{ i + 1 }}. <b>{{ g[0] }}</b></div>
            <div v-for="(e, j) in g[1]" :key="j" class="pk-dict-ex">
              <div class="pk-dict-bo" v-html="e[0]"></div>
              <div class="pk-dict-exwy" v-html="e[1]"></div>
              <div class="pk-dict-exzh" v-html="e[2]"></div>
              <div v-if="e[3].length" class="pk-dict-src">
                <template v-for="(l, k) in e[3]" :key="k">
                  <span v-if="k"> ⟷ </span>
                  <a :href="l[0]" target="_blank" rel="noopener" v-html="l[1]"></a>
                </template>
              </div>
            </div>
          </div>
          <button v-if="!allEx && data.x.length > GRP" type="button" class="pk-dict-more" @click="allEx = true">{{ t('more') }}（{{ data.x.length - GRP }}）</button>
        </section>
      </article>

      <section v-if="data.related && data.related.length" class="pk-dict-relw">
        <h3>{{ t('rel') }}</h3>
        <div class="pk-dict-rel">
          <a v-for="w in data.related" :key="w" href="#" class="pk-dict-chip" @click.prevent="look(w)">{{ w }}</a>
        </div>
      </section>
    </template>

    <p class="pk-dict-credit">
      {{ t('credit') }}
      <br />
      <a href="https://github.com/dharmamitra/dharmamitra-stardict-dictionaries" target="_blank" rel="noopener">Dharmamitra</a>
      · <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener">CC BY-SA 4.0</a>
    </p>
  </div>
</template>
