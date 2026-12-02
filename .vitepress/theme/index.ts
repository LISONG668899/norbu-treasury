import DefaultTheme from 'vitepress/theme'
import { h } from 'vue'
import { useRoute } from 'vitepress'
import NotFound from 'vitepress/dist/client/theme-default/NotFound.vue'
import TextReader from './components/TextReader.vue'
import { isTextPath } from './textmode'
import SiteHeader from './components/SiteHeader.vue'
import FootNav from './components/FootNav.vue'
import Catalog from './components/Catalog.vue'
import DictSearch from './components/DictSearch.vue'
import SavedList from './components/SavedList.vue'
import MessageForm from './components/MessageForm.vue'
import MediaImage from './components/MediaImage.vue'
// 字体：藏文用自带的 Noto Serif Tibetan Web；中文、英文与竹巴噶举网站相同（Inter + 系统黑体：苹方 / 微软雅黑），见 custom.css
import './custom.css'

export default {
  extends: DefaultTheme,
  enhanceApp({ app }) {
    // 页面里可直接使用这些组件
    app.component('Catalog', Catalog)
    app.component('DictSearch', DictSearch)
    app.component('SavedList', SavedList)
    app.component('MessageForm', MessageForm)
    app.component('MediaImage', MediaImage)
  },
  Layout() {
    const route = useRoute()
    return h(DefaultTheme.Layout, null, {
      'layout-top': () => h(SiteHeader),
      'layout-bottom': () => h(FootNav),
      // /t/ 开头的经文网址没有对应的页面文件，VitePress 会当作“找不到页面”，这里换成经文阅读页
      'not-found': () => (isTextPath(route.path) ? h(TextReader) : h(NotFound))
    })
  }
}
