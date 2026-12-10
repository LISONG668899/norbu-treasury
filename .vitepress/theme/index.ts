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
import SearchPage from './components/SearchPage.vue'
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
    app.component('SearchPage', SearchPage)
    // 网站更新后：新的离线缓存程序一接管就自动刷新一次，读者马上看到新版
    // （否则手机上第一次打开仍是旧版，要再开一次才更新）。首次安装时没有旧程序，不刷新。
    if (typeof window !== 'undefined' && 'serviceWorker' in navigator && navigator.serviceWorker.controller) {
      let done = false
      navigator.serviceWorker.addEventListener('controllerchange', () => {
        if (done) return
        done = true
        location.reload()
      })
    }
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
