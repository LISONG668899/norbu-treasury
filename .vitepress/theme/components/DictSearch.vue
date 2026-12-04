<script setup lang="ts">
// 藏文词典：藏→汉（Dharmamitra 藏汉对照词典）、藏→英（MITRA Tibetan Lexicon 的英文部分），均 CC BY-SA 4.0。
// 数据在 R2，经 /api/dict 查询（functions/api/dict.js）。与划线 AI 翻译无关，只在“词典”页使用。网址带 ?q= 便于分享、返回。
// 不显示译法次数（对读者没有实际意义）。汉文数据是大正藏繁体；简体、藏文界面在结果显示出来后再转成简体（opencc-js，只在需要时加载）。
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from '../i18n'

const { lang } = useI18n()

const L: Record<string, Record<string, string>> = {
  ph:      { bo: 'བོད་ཡིག་གམ་ Wylie འབྲི།', zh: '输入藏文或威利转写', zht: '輸入藏文或威利轉寫', en: 'Tibetan script or Wylie' },
  go:      { bo: 'འཚོལ།', zh: '查询', zht: '查詢', en: 'Look up' },
  hint:    { bo: 'དཔེར་ན།', zh: '例如：', zht: '例如：', en: 'Try:' },
  zh:      { bo: 'བོད་རྒྱའི་ཚིག་མཛོད།', zh: '藏中词典', zht: '藏中詞典', en: 'Tibetan–Chinese Dictionary' },
  en:      { bo: 'བོད་དབྱིན་ཚིག་མཛོད།', zh: '藏英词典', zht: '藏英詞典', en: 'Tibetan–English Dictionary' },
  ex:      { bo: 'དཔེ་བརྗོད།', zh: '例句', zht: '例句', en: 'Examples' },
  more:    { bo: 'དཔེ་བརྗོད་གཞན་ཡང་།', zh: '更多例句', zht: '更多例句', en: 'More examples' },
  rel:     { bo: 'འབྲེལ་ཡོད་ཚིག', zh: '相关词条', zht: '相關詞條', en: 'Related entries' },
  miss:    { bo: 'ཚིག་འདི་མ་རྙེད།', zh: '没有找到这个词', zht: '沒有找到這個詞', en: 'No entry found' },
  none:    { bo: 'མེད།', zh: '暂无', zht: '暫無', en: 'None' },
  loading: { bo: 'འཚོལ་བཞིན་པ། …', zh: '正在查询…', zht: '正在查詢…', en: 'Looking up…' },
  err:     { bo: 'འཚོལ་མ་ཐུབ། ཡང་བསྐྱར་ཚོད་ལྟ་གནང་རོགས།', zh: '查询失败，请稍后再试', zht: '查詢失敗，請稍後再試', en: 'Lookup failed. Please try again.' },
  credit:  {
    bo: 'ཚིག་མཛོད་འདི་ Dharmamitra (Sebastian Nehrdich, Kurt Keutzer) ཡིས་བོད་རྒྱ་དང་བོད་དབྱིན་གྱི་དཔེ་ཆ་ཟུང་སྒྲིག་ལས་རང་འགུལ་གྱིས་བསྒྲིགས་པ་ཡིན། ལག་ཞིབ་མ་བྱས་པས་དཔྱད་གཞིར་ཙམ་བཟུང་ནས་དྲངས་པའི་གཞུང་ལ་གཞི་བཅོལ་རོགས།',
    zh: '本词典由 Dharmamitra（Sebastian Nehrdich、Kurt Keutzer）根据藏汉、藏英平行文本自动对齐生成，英文释义由语言模型撰写，均未经人工校订，仅供参考；请以所引经文为准。',
    zht: '本詞典由 Dharmamitra（Sebastian Nehrdich、Kurt Keutzer）根據藏漢、藏英平行文本自動對齊生成，英文釋義由語言模型撰寫，均未經人工校訂，僅供參考；請以所引經文為準。',
    en: 'Generated automatically by Dharmamitra (Sebastian Nehrdich, Kurt Keutzer) from word alignments in Tibetan–Chinese and Tibetan–English parallel texts; English definitions drafted by a language model. Not checked by hand — treat entries as pointers and check the cited passages.'
  }
}
const t = (k: string) => L[k][lang.value] || L[k].bo
const EXAMPLES = ['སེམས་ཅན', 'བྱང་ཆུབ་སེམས་དཔའ', 'སྟོང་པ་ཉིད', 'ཡེ་ཤེས', 'sems can']

type ZhEx = [string, string, string, [string, string][]]
type Sense = [string, string[], string, [string, string, string, string][]]
type Entry = {
  q: string; w?: string; y?: string; missing?: boolean; related: string[]
  zh?: { r?: string[]; x?: [string, ZhEx[]][]; h?: string } | null
  en?: { s: Sense[] } | null
}

const input = ref('')
const state = ref<'idle' | 'loading' | 'ok' | 'err'>('idle')
const data = ref<Entry | null>(null)
const GRP = 8                 // 汉译例句先显示前 8 种译法，其余点“更多例句”
const allEx = ref(false)
const box = ref<HTMLElement | null>(null)
// 英文界面先列英译，其余界面先列汉译
const order = computed(() => (lang.value === 'en' ? ['en', 'zh'] : ['zh', 'en']))

// 简体和藏文界面：结果显示出来后，把汉文部分转成简体（繁体、英文界面保留大正藏繁体原文）
let t2s: ((s: string) => string) | null = null
async function toSimplified() {
  if (lang.value === 'zht' || lang.value === 'en' || !box.value) return   // 简体、藏文界面都显示简体
  if (!t2s) {
    const OpenCC: any = await import('opencc-js/t2cn')
    t2s = OpenCC.Converter({ from: 'tw', to: 'cn' })
  }
  const walker = document.createTreeWalker(box.value, NodeFilter.SHOW_TEXT)
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const v = n.nodeValue || ''
    if (/[一-鿿]/.test(v)) n.nodeValue = t2s!(v)
  }
}
watch([data, allEx], async () => { await nextTick(); toSimplified() })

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
    allEx.value = false
    data.value = j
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

    <div v-if="state === 'ok' && data" ref="box">
      <p v-if="data.missing" class="pk-dict-note">{{ t('miss') }}：{{ data.q }}</p>

      <article v-else class="pk-dict-entry">
        <header>
          <h2 class="pk-dict-head">{{ data.w }}</h2>
          <div v-if="data.y" class="pk-dict-wy">{{ data.y }}</div>
        </header>

        <template v-for="part in order" :key="part">
          <!-- 藏→汉 -->
          <section v-if="part === 'zh'" class="pk-dict-part">
            <h3>{{ t('zh') }}</h3>
            <p v-if="!data.zh" class="pk-dict-note">{{ t('none') }}</p>
            <div v-else-if="data.zh.h" class="pk-dict-raw" v-html="data.zh.h"></div>
            <template v-else>
              <div class="pk-dict-rend">
                <template v-for="(r, i) in data.zh.r" :key="i">
                  <a v-if="data.zh.x && i < data.zh.x.length" href="#" class="pk-dict-zh" @click.prevent="jump(i)">{{ r }}</a>
                  <span v-else class="pk-dict-zh">{{ r }}</span>
                </template>
              </div>
              <template v-if="data.zh.x && data.zh.x.length">
                <h4>{{ t('ex') }}</h4>
                <div v-for="(g, i) in allEx ? data.zh.x : data.zh.x.slice(0, GRP)" :key="i" :id="'pk-dx-' + i" class="pk-dict-grp">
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
                <button v-if="!allEx && data.zh.x.length > GRP" type="button" class="pk-dict-more" @click="allEx = true">{{ t('more') }}</button>
              </template>
            </template>
          </section>

          <!-- 藏→英 -->
          <section v-else class="pk-dict-part">
            <h3>{{ t('en') }}</h3>
            <p v-if="!data.en" class="pk-dict-note">{{ t('none') }}</p>
            <ol v-else class="pk-dict-senses" lang="en">
              <li v-for="(s, i) in data.en.s" :key="i">
                <div class="pk-dict-def" v-html="s[0]"></div>
                <div v-if="s[1].length" class="pk-dict-enr">{{ s[1].join(', ') }}</div>
                <div v-if="s[2]" class="pk-dict-enote" v-html="s[2]"></div>
                <div v-for="(e, j) in s[3]" :key="j" class="pk-dict-ex">
                  <div class="pk-dict-bo" v-html="e[0]"></div>
                  <div class="pk-dict-exen" v-html="e[1]"></div>
                  <div class="pk-dict-src">
                    <a v-if="e[3]" :href="e[3]" target="_blank" rel="noopener">{{ e[2] || 'dharmamitra.org' }}</a>
                    <span v-else>{{ e[2] }}</span>
                  </div>
                </div>
              </li>
            </ol>
          </section>
        </template>
      </article>

      <section v-if="data.related && data.related.length" class="pk-dict-relw">
        <h3>{{ t('rel') }}</h3>
        <div class="pk-dict-rel">
          <a v-for="w in data.related" :key="w" href="#" class="pk-dict-chip" @click.prevent="look(w)">{{ w }}</a>
        </div>
      </section>
    </div>

    <p class="pk-dict-credit">
      {{ t('credit') }}
      <br />
      <a href="https://github.com/dharmamitra/dharmamitra-stardict-dictionaries" target="_blank" rel="noopener">Dharmamitra</a>
      · <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener">CC BY-SA 4.0</a>
    </p>
  </div>
</template>
