# PUNDARIKA（པདྨ་དཀར་པོ།）

纯藏文网站，收录不限于竹巴噶举。以竹巴噶举网站（drukpa-library）为底本修改：VitePress 1.6.4 + Cloudflare Pages + PWA。

## 本地运行

    npm ci
    npm run docs:dev        # 本地预览
    npm run docs:build      # 构建，结果在 .vitepress/dist

## 目录结构（路径用短英文，避免藏文网址过长）

    index.md                       首页：七大类（frontmatter 的 catalog.items）
                                   每一类点开都是第二层：26 个经龛（ཀ–ལ）
    ka-bstan/                      སྡེ་དགེ་བཀའ་འགྱུར་བཞུགས་སོ།（德格甘珠尔）
    bstan-gyur/                    སྡེ་དགེ་བསྟན་འགྱུར་བཞུགས་སོ།（德格丹珠尔）
    gsung-bum/                     གསུང་འབུམ་སྣ་ཚོགས་ཀྱི་སྐོར།
    dpe-tshogs/                    དཔེ་ཚོགས་ཕྱོགས་བསྒྲིགས་སྐོར།
    chos-byung/                    ཆོས་འབྱུང་དང་ལོ་རྒྱུས་སྐོར།
      ka/                          第三层：ཀ 函所收各篇
    rnam-thar/                     རྣམ་ཐར་གསེར་ཕྲེང་གི་སྐོར།
    sgrub-thabs/                   སྒྲུབ་ཐབས་དང་ཆོ་གའི་སྐོར།
    rig-gzhung/                    གནའ་དེང་རིག་གཞུང་གི་སྐོར།
    saved/                         收藏页（存在读者本机浏览器，不上传）
    message/                       留言页
    functions/api/message.js       留言接口（Cloudflare Pages Function）

目录样式：`catalog.style` 填 list（长条）、grid（两列）或 shrine（经龛）。
没有 link 的项目显示为暂不可点；内容做好后补上 link 并建对应文件夹。

## 多语言网址

藏文在根目录 `/`；简体 `/zh/`、繁體 `/zh-hant/`、English `/en/` 只翻译基础架构（按钮、导航、提示语）；目录和经文一律只用藏文，页面上不混排两种文字的译名，
由 `scripts/gen-locales.mjs` 在 `npm run docs:dev` / `docs:build` 时根据藏文目录页自动生成，不必手写，也不进仓库。
经文页只有藏文一份；目录里指向经文的链接在各语言网址下都指回藏文页。
界面词条在 `.vitepress/theme/i18n.ts`；收藏、留言等界面页（`ui_page: true`）的标题译名写在其 `title_i18n`。

## 段落翻译（Claude Haiku 5.5）

接口：`functions/api/translate.js`。开通时在 Cloudflare 本项目 Settings 里：
Variables and Secrets 添加 Secret `ANTHROPIC_API_KEY`；Bindings 添加 KV namespace，变量名 `TRANSLATIONS`。
可选：`DAILY_LIMIT_USD`（每日费用上限，默认 1 美元）、`TRANSLATE_MODEL`（默认 claude-haiku-5-5）。
未设置密钥时网页显示“翻译功能尚未开通”，不影响其他功能。

## 留言功能的一次性设置

Cloudflare → Workers & Pages → 本项目 → Settings → Bindings → Add → KV namespace，
变量名 `MESSAGES`，新建一个命名空间（如 pundarika-messages）。保存后重新部署一次。
查看留言：Cloudflare → Storage & Databases → Workers KV → 该命名空间。

## 防爬

`public/robots.txt` 只允许主要搜索引擎，其余（含 AI 训练爬虫）一律禁止；
另在 Cloudflare 后台开启 AI 爬虫拦截与 Bot Fight Mode。复制粘贴不受限制。

## 图片与 Cloudflare R2

唐卡高清图、PDF 原件不进本仓库（Cloudflare Pages 单文件上限 25 MiB、免费版每站 20,000 个文件）。

1. 在 Cloudflare 建一个 R2 存储桶，开启公开访问并绑定子域名，如 `media.你的域名`。
2. 在 Cloudflare Pages 项目的环境变量里加：`VITE_MEDIA_BASE = https://media.你的域名`
3. 每幅图一个文件夹：`thangka/0001/thumb.webp`、`display.webp`、`original.jpg`（由图片处理脚本生成后上传）。
4. 页面里写：`<MediaImage id="thangka/0001" caption="……" />`

本地开发不设该变量时，图片从 `public/media/` 读取（该文件夹已排除在仓库之外）。
PWA 离线缓存只缓存网站本身，R2 的原图不缓存，缩略图最多缓存 300 张。

## 经文存放在 Cloudflare R2

Cloudflare Pages 免费版每个网站最多 20,000 个文件，经文一多就会超出，所以经文正文不生成网页文件，而是存放在 R2：

- 原稿：`texts/<文件夹>/<篇名>.md`（文件夹、篇名只用英文字母、数字、- _），开头写 `title:` 篇名；正文可写 HTML 或纯藏文段落（空一行分段）。格式说明见 `scripts/texts.mjs` 开头。
- 网址：`/t/<文件夹>/<篇名>`，由 `functions/t/[[path]].js` 从 R2 取出正文，浏览器里由 `TextReader.vue` 显示（翻译、收藏、阅读位置照常可用）。
- 目录页：在 frontmatter 写 `catalog: { style: list, texts: <文件夹> }`，该文件夹的文章清单自动从 R2 取出。
- 搜索：R2 经文的篇名由 `/api/search` 搜索，结果接在站内搜索结果后面。
- 上传：推送到 GitHub 后，`.github/workflows/texts.yml` 自动运行 `scripts/texts.mjs`，只上传有改动的文件，删掉的也会从 R2 删除。

Cloudflare 设置（师兄帐户里的 lotustrove 项目）：
- R2 存储桶 `lotustrove-texts`，在 Pages 项目 → 设置 → 绑定 里绑定为 `TEXTS`；
- R2 存储桶 `lotustrove-media`（图片、PDF），自定义域 `media.lotustrove.org`，环境变量 `VITE_MEDIA_BASE`；
- KV 命名空间 `TRANSLATIONS`（绑定变量名也是 `TRANSLATIONS`），缓存选段翻译；
- GitHub 仓库 Secrets：`R2_ACCESS_KEY_ID`、`R2_SECRET_ACCESS_KEY`、`CLOUDFLARE_ACCOUNT_ID`。
