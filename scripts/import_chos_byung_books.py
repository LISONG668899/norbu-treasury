#!/usr/bin/env python3
"""
教史与史籍：把一批教史（每部一个 Word .docx 或 Apple Pages .pages 文件）导入为“一部一个豆腐块”。
每部生成 texts/chos-byung/<代号>/NN.md（按原书的章节分篇），以及网页 chos-byung/<代号>/index.md。

用法：python3 scripts/import_chos_byung_books.py <原稿文件夹> [代号 …]
     原稿文件夹里放各部原稿（文件名与下面 BOOKS 里的 file 对应）；不写代号就全部导入。

分篇（各部原稿体例不同，按书指定 mode）：
  sym    以 “༄། །……” “༈ ……” 起头的短段为章题（阿梅夏等著作的通行排法）
  style  Word 段落样式为章题样式（如 དབའ་བཞེད 的 “ཁ་བྱང་ཅུང་བ།”）
  toc    书前有 “དཀར་ཆག” 目录：按目录顺序在正文里找到各章题（容许个别字的出入）
  web    从网页复制的稿子：以页眉 “previous ‹章题› next” 里的章题为准
  dumbu  《青史》：按 “དུམ་བུ་…པ།” 分章
  leu    按 “ལེའུ་…པ།” 分章
  none   不分章
  全书不足 15 万字的，不分篇，章题作为正文里的小标题。
清理（不改动经文文字）：网页残留的导航字样、扫描页码行（― TNT06_Page_0008 ― 之类）、
“[མ་དཔེ་གཟིགས་ན་འདིར་གནོན།]” 一律去掉；以 tsheg 结尾、被折成两段的行接回一段；
单独一行的 ༼༡༢༽ 是原书页码，显示为页码标记。
"""
import difflib, html, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_texts import split_long, space_shad, pages_text
from import_chapters import render

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')

# 排列顺序 = 网页上豆腐块的顺序（大致按成书年代）
BOOKS = [
    dict(slug='dba-bzhed', file='དབའ་བཞེད།.docx', mode='style', title='དབའ་བཞེད།',
         i18n=('拔协', '拔協', "The dBa' bzhed")),
    dict(slug='bu-ston', file='བུ་སྟོན་ཆོས་འབྱུང་།.docx', mode='leu', title='བུ་སྟོན་ཆོས་འབྱུང་།',
         i18n=('布顿佛教史', '布頓佛教史', "Buton's History of Buddhism")),
    dict(slug='deb-dmar', file='དེབ་ཐེར་དམར་པོ།.docx', mode='toc', title='དེབ་ཐེར་དམར་པོ།',
         extra=[r'^དེབ་ཐེར་དམར་པོའི་ནང་གི་གལ་ཆེའི་ཚིག'],      # 书后“要词注释”，章题折成两行
         i18n=('红史', '紅史', 'The Red Annals')),
    dict(slug='ta-si-bka-chems', file='ཏ་སི་བྱང་བྱང་ཆུབ་རྒྱལ་མཚན་གྱི་བཀའ་ཆེམས།.docx', mode='toc',
         title='ཏ་སི་བྱང་ཆུབ་རྒྱལ་མཚན་གྱི་བཀའ་ཆེམས།',
         i18n=('大司徒绛曲坚赞遗训', '大司徒絳曲堅贊遺訓', "Tai Situ Changchub Gyaltsen's Testament")),
    dict(slug='lho-rong', file='ལྷོ་རོང་ཆོས་འབྱུང་།.docx', mode='toc', title='ལྷོ་རོང་ཆོས་འབྱུང་།',
         i18n=('洛绒教法史', '洛絨教法史', 'The Lhorong Dharma History')),
    dict(slug='deb-sngon', file='དེབ་ཐེར་སྔོན་པོ།.docx', mode='dumbu', title='དེབ་ཐེར་སྔོན་པོ།',
         i18n=('青史', '青史', 'The Blue Annals')),
    dict(slug='padma-dkar-po', file='ཆོས་འབྱུང་བསྟན་པའི་པདྨོ་རྒྱས་པའི་ཉིན་བྱེད།.docx', mode='none',
         title='ཆོས་འབྱུང་བསྟན་པའི་པདྨོ་རྒྱས་པའི་ཉིན་བྱེད།',
         i18n=('白玛噶波佛教史', '白瑪噶波佛教史', "Pema Karpo's History of Buddhism")),
    dict(slug='rgya-gar', file='རྒྱ་གར་ཆོས་འབྱུང་།  ཏཱ་ར་ནཱ་ཐ།.docx', mode='none', title='རྒྱ་གར་ཆོས་འབྱུང་། ཏཱ་ར་ནཱ་ཐ།',
         i18n=('多罗那他印度佛教史', '多羅那他印度佛教史', "Taranatha's History of Buddhism in India")),
    dict(slug='dus-khor', file='དཔལ་དུས་ཀྱི་འཁོར་ལོའི་ཆོས་སྐོར་གྱི་འབྱུང་ཁུངས་ཉེར་མཁོ་བསྡུས་པ་བཞུགས་སོ། །ཏཱ་ར་ནཱ་ཐ།.docx',
         mode='none', title='དཔལ་དུས་ཀྱི་འཁོར་ལོའི་ཆོས་སྐོར་གྱི་འབྱུང་ཁུངས་ཉེར་མཁོ་བསྡུས་པ། ཏཱ་ར་ནཱ་ཐ།',
         i18n=('多罗那他时轮法源', '多羅那他時輪法源', "Taranatha's Origins of the Kalachakra Teachings")),
    dict(slug='gshin-rje-rgyas-pa', file='རྒྱུད་རྒྱལ་གཤིན་རྗེ་གཤེད་སྐོར་གྱི་ཆོས་འབྱུང་།.docx', mode='none',
         title='རྒྱུད་རྒྱལ་གཤིན་རྗེ་གཤེད་སྐོར་གྱི་ཆོས་འབྱུང་།', i18n=('续王大威德金刚法类源流', '續王大威德金剛法類源流', 'Origins of the Vajrabhairava Teachings, King of Tantras')),
    # 阿梅夏·贡噶索南的诸部教法史
    dict(slug='gsang-dus', file='དཔལ་གསང་བ་འདུས་པའི་དམ་པའི་ཆོས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་ངོ་མཚར་རིན་པོ་ཆེའི་བང་མཛོད་ཅེས་བྱ་བ།.docx',
         mode='sym', title='དཔལ་གསང་བ་འདུས་པའི་དམ་པའི་ཆོས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་ངོ་མཚར་རིན་པོ་ཆེའི་བང་མཛོད།', i18n=('吉祥密集正法源流善说·稀有宝藏', '吉祥密集正法源流善說·稀有寶藏', 'Origins of the Glorious Guhyasamāja Dharma: A Wondrous Treasury')),
    dict(slug='bde-mchog-yid-bzhin', file='དཔལ་འཁོར་ལོ་བདེ་མཆོག་གི་དམ་པའི་ཆོས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་ཡིད་བཞིན་རིན་པོ་ཆེའི་ཕྲེང་བ་དགོས་འདོད་ཀུན་འབྱུང་ཞེས་བྱ་བ།.docx',
         mode='sym', title='དཔལ་འཁོར་ལོ་བདེ་མཆོག་གི་དམ་པའི་ཆོས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་ཡིད་བཞིན་རིན་པོ་ཆེའི་ཕྲེང་བ་དགོས་འདོད་ཀུན་འབྱུང་།', i18n=('吉祥胜乐轮正法源流善说·能生一切所求如意宝鬘', '吉祥勝樂輪正法源流善說·能生一切所求如意寶鬘', 'Origins of the Glorious Cakrasaṃvara Dharma: A Wish-Fulfilling Jewel Garland that Yields All One Seeks')),
    dict(slug='bde-mchog-sa-skya', file='དཔལ་ས་སྐྱ་པའི་ཡབ་ཆོས་ཀྱི་ཉིང་ཁུ་འཁོར་ལོ་སྡོམ་པའི་དམ་པའི་ཆོས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་བདེ་མཆོག་ཆོས་ཀུན་གསལ་བའི་ཉིན་བྱེད་ཅེས་བྱ་བ།.docx',
         mode='sym', title='དཔལ་ས་སྐྱ་པའི་ཡབ་ཆོས་ཀྱི་ཉིང་ཁུ་འཁོར་ལོ་སྡོམ་པའི་དམ་པའི་ཆོས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་བདེ་མཆོག་ཆོས་ཀུན་གསལ་བའི་ཉིན་བྱེད།', i18n=('吉祥萨迦派父法精髓·胜乐轮正法源流', '吉祥薩迦派父法精髓·勝樂輪正法源流', 'Origins of the Cakrasaṃvara Dharma, Heart of the Sakya Paternal Teachings')),
    dict(slug='gshin-rje-gshed', file='དཔལ་གཤིན་རྗེ་གཤེད་སྐོར་གྱི་དམ་པའི་ཆོས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་འཇམ་དཔལ་ཆོས་ཀུན་གསལ་བའི་ཉིན་བྱེད་ཅེས་བྱ་བ།.docx',
         mode='sym', title='དཔལ་གཤིན་རྗེ་གཤེད་སྐོར་གྱི་དམ་པའི་ཆོས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་འཇམ་དཔལ་ཆོས་ཀུན་གསལ་བའི་ཉིན་བྱེད།', i18n=('吉祥阎魔敌类正法源流', '吉祥閻魔敵類正法源流', 'Origins of the Glorious Yamāntaka Teachings')),
    dict(slug='nag-po-chen-po', file='དཔལ་རྡོ་རྗེ་ནག་པོ་ཆེན་པོའི་ཟབ་མོའི་ཆོས་སྐོར་རྣམས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་བསྟན་སྲུང་ཆོས་ཀུན་གསལ་བའི་ཉིན་བྱེད་ཅེས་བྱ་བ།.docx',
         mode='sym', title='དཔལ་རྡོ་རྗེ་ནག་པོ་ཆེན་པོའི་ཟབ་མོའི་ཆོས་སྐོར་རྣམས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་བསྟན་སྲུང་ཆོས་ཀུན་གསལ་བའི་ཉིན་བྱེད།', i18n=('吉祥金刚大黑天甚深法类生起源流', '吉祥金剛大黑天甚深法類生起源流', 'Origins of the Profound Teachings of Glorious Vajra Mahākāla')),
    dict(slug='bka-gdams', file='བཀའ་གདམས་པ་རྣམས་ཀྱི་དམ་པའི་ཆོས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་ངོ་མཚར་རྒྱ་མཚོ།  ཀུན་དགའ་བསོད་ནམས།.docx',
         mode='web', title='བཀའ་གདམས་པ་རྣམས་ཀྱི་དམ་པའི་ཆོས་བྱུང་བའི་ཚུལ་ལེགས་པར་བཤད་པ་ངོ་མཚར་རྒྱ་མཚོ།', i18n=('噶当派正法源流善说·稀有大海', '噶當派正法源流善說·稀有大海', 'Origins of the Kadampa Dharma: A Wondrous Ocean')),
    dict(slug='sa-skya-gdung-rabs', file='དཔལ་ལྡན་ས་སྐྱ་པའི་གདུང་རབས་རིན་པོ་ཆེ་ཇི་ལྟར་བྱོན་པའི་ཚུལ་གྱི་རྣམ་པར་ཐར་པ་ངོ་མཚར་རིན་པོ་ཆེའི་བང་མཛོད།.docx',
         mode='sym', title='དཔལ་ལྡན་ས་སྐྱ་པའི་གདུང་རབས་རིན་པོ་ཆེ་ཇི་ལྟར་བྱོན་པའི་ཚུལ་གྱི་རྣམ་པར་ཐར་པ་ངོ་མཚར་རིན་པོ་ཆེའི་བང་མཛོད།',
         i18n=('萨迦世系史', '薩迦世系史', 'The Genealogy of the Sakya')),
    dict(slug='mkhyen-brtse', file='མཁྱེན་བརྩེའི་ཆོས་འབྱུང་།.docx', mode='web', title='མཁྱེན་བརྩེའི་ཆོས་འབྱུང་།', i18n=('钦哲教法史', '欽哲教法史', "Khyentse's History of the Dharma")),
    dict(slug='bka-brgyud-mig-byed', file='ཆོསའབྱུང་པ་མིག་འབྱེད་འོད་སྟོང་། 20  ༢༠༢༡ ༣ ༣༢.docx', mode='none',
         title='བཀའ་བརྒྱུད་རིན་པོ་ཆེའི་ཆོས་འབྱུང་མིག་འབྱེད་འོད་སྟོང་།', i18n=('噶举仁波切教法源流·启明千道日光', '噶舉仁波切教法源流·啟明千道日光', 'History of the Precious Kagyu: A Thousand Rays of Light that Open the Eyes')),
    dict(slug='ba-rom', file='འབའ་རོམ་བཀའ་བརྒྱུད་ཀྱི་རྣམ་ཐར་ཆོས་འབྱུང་མདོར་བསྡུས་གསལ་བྱེད་སྒྲོན་མེ།  ཚང་གསར་བློ་གྲ 2.docx',
         mode='sym', title='འབའ་རོམ་བཀའ་བརྒྱུད་ཀྱི་རྣམ་ཐར་ཆོས་འབྱུང་མདོར་བསྡུས་གསལ་བྱེད་སྒྲོན་མེ།', i18n=('巴绒噶举解脱传与法源略叙·明灯', '巴絨噶舉解脫傳與法源略敘·明燈', 'Lives and Dharma Origins of the Barom Kagyu in Brief: A Clarifying Lamp')),
    dict(slug='gu-bkra', file='གུ་བཀྲའི་ཆོས་འབྱུང་།.pages', mode='web', title='གུ་བཀྲའི་ཆོས་འབྱུང་།',
         i18n=('古扎佛教史', '古紮佛教史', "Guru Tashi's History of the Nyingma")),
]

SINGLE_LIMIT = 150_000      # 不足这么多字的不分篇
SPLIT_SIZE = 100_000        # 没有章题可分、又特别长的书：约每十万字一篇（在段落处断开）
TIBNUM = str.maketrans('0123456789', '༠༡༢༣༤༥༦༧༨༩')

# ---------- 读原稿 ----------
JUNK = {'Nitartha Digital Library', 'Tibetan', 'Table of ContentsShare', 'Search Options', 'Search This Text', '➤',
        '[མ་དཔེ་གཟིགས་ན་འདིར་གནོན།]', 'ཤོག་སྟོང་།'}
WEBHEAD = re.compile(r'^(?:no )?previous\t(.*?)\t(?:next|ne)?\s*$')


def clean(t):
    t = t.replace('\xa0', ' ').replace('\t', ' ').replace('​', '')
    return re.sub(r' {2,}', ' ', t).strip()


def read(path):
    """[(文字, 样式名)]；同时收集网页稿里的章题"""
    raw = []
    if path.endswith('.pages'):
        raw = [(x, '') for x in pages_text(path).split('\n')]
    else:
        import docx
        raw = [(p.text, p.style.name if p.style is not None else '') for p in docx.Document(path).paragraphs]
    out, web = [], []
    for t, st in raw:
        for line in t.split('\n'):
            m = WEBHEAD.match(line.strip())
            if m:
                h = clean(m.group(1))
                if h and h not in web: web.append(h)
                continue
            line = clean(line)
            if not line or line in JUNK: continue
            if re.match(r'^―.*_Page_\d+.*―$', line) or re.match(r'^\d+-\d+$', line): continue
            out.append([line, st])
    # 以 tsheg 结尾、折成两段的，接回一段（页码行、章题行不接）
    k = 0
    while k + 1 < len(out):
        if out[k][0].endswith('་') and not re.match(r'^༼[༠-༩]+༽$', out[k + 1][0]) and out[k][1] == out[k + 1][1] \
                and out[k + 1][0] not in web and len(out[k][0]) > 3:
            out[k][0] += out.pop(k + 1)[0]
        else:
            k += 1
    return out, web


# ---------- 找章题 ----------
SYM = re.compile(r'^(༄[།༎]?\s*[།༎]|༈)\s*')
squash = lambda s: re.sub(r'[\s་༌།༎]', '', s)


def heads_sym(ps, book):
    return [i for i, (t, _) in enumerate(ps) if len(t) < 220 and SYM.match(t) and not t.startswith('༄༅')]


def heads_style(ps, book):
    sty = collections_most_heading_style(ps)
    return [i for i, (t, s) in enumerate(ps) if s == sty and i > 1]


def collections_most_heading_style(ps):
    from collections import Counter
    c = Counter(s for t, s in ps if len(t) < 100)
    c.pop('Normal', None); c.pop('', None)
    # 正文样式是最常见的长段样式
    body = Counter(s for t, s in ps if len(t) >= 100).most_common(1)
    if body: c.pop(body[0][0], None)
    return c.most_common(1)[0][0] if c else None


def heads_toc(ps, book):
    i = next(k for k, (t, _) in enumerate(ps) if squash(t) == 'དཀརཆག')
    toc, k = [], i + 1
    sim = lambda a, b: difflib.SequenceMatcher(None, squash(a), squash(b)).ratio()
    while k < len(ps) and len(ps[k][0]) < 160:
        t = ps[k][0]
        if re.fullmatch(r'[\d༠-༩\s]+', t): k += 1; continue
        if any(sim(t, x) > 0.97 for x in toc): break     # 目录里已有的一项又出现：正文开始
        toc.append(t); k += 1
    found, cont, ptr, j = [], set(), 0, k
    while j < len(ps) and ptr < len(toc):
        t = ps[j][0]
        if len(t) <= 200:
            for skip in range(0, 3):                      # 原稿偶有目录有、正文无的，跳过一两条
                q = ptr + skip
                if q >= len(toc): break
                # 目录里折成两行的章题，正文里是一行
                if q + 1 < len(toc) and sim(t, toc[q] + toc[q + 1]) > 0.85 and sim(t, toc[q]) < 0.85:
                    found.append(j); ptr = q + 2; break
                if sim(t, toc[q]) > 0.82:
                    found.append(j); ptr = q + 1
                    # 正文里也折成两行：下一行就是目录的下一项
                    if ptr < len(toc) and j + 1 < len(ps) and sim(ps[j + 1][0], toc[ptr]) > 0.82 \
                            and not re.match(r'^\S+པ།', toc[ptr]):
                        cont.add(j + 1); ptr += 1; j += 1
                    break
        j += 1
    book['_toc_start'], book['_toc_end'], book['_cont'] = i, k, cont
    return found


def heads_web(ps, book):
    web = book['_web']
    lines = [t for t, _ in ps]
    # 第一章的章题只在页眉里、正文没有单独一行：补在最前面
    if web and web[0] not in lines and squash(web[0]) != 'དཀརཆག':
        ps.insert(0, [web[0], ''])
    hs, seen = [], set()
    for i, (t, _) in enumerate(ps):
        if (t in web and t not in seen and squash(t) != 'དཀརཆག') or \
                (len(t) < 160 and re.match(r'^(སྤྱི|སྦྱི)་དོན་\S+?(པ|པོ)།', t) and t not in seen and i > 3):
            hs.append(i); seen.add(t)
    return hs


def heads_dumbu(ps, book):
    # 书前目录里也有 དུམ་བུ：只取正文里的（每个 དུམ་བུ 名第二次出现）
    cand = [i for i, (t, _) in enumerate(ps) if re.match(r'^དུམ་བུ་+\S+པ།$', t) or re.match(r'^དུམ་བུ་+དང་པོ།$', t)]
    first = {}
    out = []
    for i in cand:
        key = squash(ps[i][0])
        if key in first: out.append(i)
        else: first[key] = i
    return out


def heads_leu(ps, book):
    return [i for i, (t, _) in enumerate(ps) if re.match(r'^ལེའུ་\S+?(པ|པོ)།', t) and len(t) < 160]


MODES = dict(sym=heads_sym, style=heads_style, toc=heads_toc, web=heads_web, dumbu=heads_dumbu, leu=heads_leu,
             none=lambda ps, b: [])


# ---------- 输出 ----------
esc = lambda s: html.escape(s, quote=False)
FOLIO = re.compile(r'^༼([༠-༩]+)༽$')


def body_html(paras):
    """一串段落 → HTML；页码行显示为页码标记"""
    out, buf = [], []
    def flush():
        if buf: out.extend(render(buf)); buf.clear()
    for t in paras:
        m = FOLIO.match(t)
        if m:
            flush(); out.append(f'<div class="rz-folio">{m.group(1)}</div>')
        else:
            buf.append(t)
    flush()
    return out


def head_title(t):
    return SYM.sub('', t).strip()


def write(path, title, order, lines):
    md = ['---', f'title: {title}', f'order: {order}', '---', ''] + lines
    open(path, 'w', encoding='utf-8').write(space_shad('\n'.join(md) + '\n'))


def src_path(src_dir, name):
    # 藏文文件名太长（超过 255 字节）时无法原名存放：解压时改成短名，另存 map.json（[短名路径, 原名, 大小]）
    m = os.path.join(src_dir, 'map.json')
    if os.path.exists(m):
        for p, n, _ in json.load(open(m)):
            if n == name: return p
    return os.path.join(src_dir, name)


def do_book(src_dir, book):
    path = src_path(src_dir, book['file'])
    ps, web = read(path)
    book['_web'] = web
    total = sum(len(t) for t, _ in ps)
    hs = MODES[book['mode']](ps, book)
    # 另行指定的章题（原稿目录、标记都没有覆盖到的），下一行很短的是章题的后半
    for rx in book.get('extra', []):
        for i, (t, _) in enumerate(ps):
            if re.match(rx, t) and len(t) < 160 and i not in hs:
                hs.append(i)
                if i + 1 < len(ps) and len(ps[i + 1][0]) < 30:
                    book.setdefault('_cont', set()).add(i + 1)
        hs.sort()
    # 章题后面紧接着另一章题（如 ༄ 大段下的第一个 ༈），前一个并到后一个里作上级标题
    root = os.path.join(ROOT, 'texts', 'chos-byung', book['slug'])
    os.makedirs(root, exist_ok=True)
    for f in os.listdir(root):
        if f.endswith('.md'): os.remove(os.path.join(root, f))
    hset = set(hs)
    if len(hs) < 2 and total > SPLIT_SIZE * 3:
        return split_by_size(ps, book, root, total)
    if total < SINGLE_LIMIT or len(hs) < 2:
        lines = [f'<h1 class="rz-t-title">{esc(book["title"])}</h1>', '']
        buf = []
        for i, (t, _) in enumerate(ps):
            if i in hset:
                lines += body_html(buf); buf = []
                lines.append(f'<p class="rz-t-head">{esc(head_title(t))}</p>')
            else:
                buf.append(t)
        lines += body_html(buf)
        write(os.path.join(root, '01.md'), book['title'], 1, lines)
        print(f'  {book["slug"]}: 一篇（{total:,} 字，章题 {len(hs)} 个作小标题）')
        return [(book['title'], total)]
    # 分篇
    secs = []
    front = [t for t, _ in ps[:hs[0]]]
    while front and squash(front[0]) == squash(book['title'].split('། ')[0]):   # 扉页第一行就是书名
        front.pop(0)
    if book['mode'] == 'toc':      # 书前目录不进扉页（目录篇里另列）
        a, b = book['_toc_start'], book['_toc_end']
        front = [t for k, (t, _) in enumerate(ps[:hs[0]]) if not (a <= k < b)]
        while front and squash(front[0]) == squash(book['title']): front.pop(0)
    j = 0
    while j < len(hs):
        i = hs[j]
        upper = None
        nxt = hs[j + 1] if j + 1 < len(hs) else len(ps)
        if nxt == i + 1 and j + 1 < len(hs):           # 空章（只有标题）：作下一篇的上级标题
            upper = head_title(ps[i][0]); j += 1; i = hs[j]
            nxt = hs[j + 1] if j + 1 < len(hs) else len(ps)
        cont = book.get('_cont', set())
        title = head_title(ps[i][0]) + ''.join(' ' + ps[c][0] for c in range(i + 1, nxt) if c in cont)
        secs.append((upper, title, [t for c, (t, _) in enumerate(ps[i + 1:nxt], i + 1) if c not in cont]))
        j += 1
    # 00 目录篇：书名 + 扉页 + 目录
    lines = [f'<h1 class="rz-t-title">{esc(book["title"])}</h1>', '']
    lines += body_html(front) + ['', '<p class="rz-t-head">དཀར་ཆག</p>', '']
    for up, h, _ in secs:
        if up: lines.append(f'<p class="bo-verse">{esc(up)}</p>')
        lines.append(f'<p class="bo-verse">{esc(h)}</p>')
    lines[-1] = lines[-1].replace('class="bo-verse"', 'class="bo-verse last"')
    write(os.path.join(root, '00.md'), 'དཀར་ཆག', 0, lines)
    out = [('དཀར་ཆག', sum(len(t) for t in front))]
    for n, (up, h, body) in enumerate(secs, 1):
        lines = []
        if up: lines += [f'<p class="rz-t-author">{esc(up)}</p>', '']
        lines += [f'<h1 class="rz-t-title">{esc(h)}</h1>', '']
        lines += body_html(body)
        write(os.path.join(root, f'{n:02d}.md'), h, n, lines)
        out.append((h, sum(len(t) for t in body)))
    print(f'  {book["slug"]}: {len(secs)} 篇 + 目录（{total:,} 字，最长一篇 {max(x[1] for x in out):,} 字）')
    return out


def first_phrase(paras, n=60):
    """一篇开头的第一句（到第一个 “།”）；太长就在 tsheg 处截断"""
    t = re.sub(r'^[༄༅༈།༎\s]+', '', paras[0])
    m = re.match(r'([^།]{4,%d})།' % n, t)
    if m: return m.group(1).strip() + '།'
    cut = t[:n * 2 // 3]
    return cut[:cut.rfind('་')] + ' …' if '་' in cut else cut + ' …'


def split_by_size(ps, book, root, total):
    paras = [t for t, _ in ps]
    parts, cur, size = [], [], 0
    for t in paras:
        if cur and size + len(t) > SPLIT_SIZE and size > SPLIT_SIZE * 0.5:
            parts.append(cur); cur, size = [], 0
        cur.append(t); size += len(t)
    if cur:
        if parts and size < SPLIT_SIZE * 0.3: parts[-1] += cur
        else: parts.append(cur)
    out = []
    for n, body in enumerate(parts, 1):
        title = f'{str(n).translate(TIBNUM)}། {first_phrase(body)}'
        lines = []
        if n == 1: lines += [f'<h1 class="rz-t-title">{esc(book["title"])}</h1>', '']
        lines += [f'<p class="rz-t-author">{esc(book["title"])} {str(n).translate(TIBNUM)}/{str(len(parts)).translate(TIBNUM)}</p>', ''] if n > 1 else []
        lines += body_html(body)
        write(os.path.join(root, f'{n:02d}.md'), title, n, lines)
        out.append((title, sum(len(t) for t in body)))
    print(f'  {book["slug"]}: 无章题，按篇幅分 {len(parts)} 篇（{total:,} 字）')
    return out


def page(book):
    return '\n'.join([
        '---', 'layout: page', f'title: {book["title"]}',
        f'# 教史：各篇清单存放在 R2，来自 texts/chos-byung/{book["slug"]}/（scripts/import_chos_byung_books.py 从原稿按章拆出）',
        'search: false', 'catalog:', '  style: list', f'  texts: chos-byung/{book["slug"]}', '---', '', '<Catalog />', ''])


def main():
    src = os.path.expanduser(sys.argv[1])
    want = set(sys.argv[2:])
    report = {}
    for b in BOOKS:
        if want and b['slug'] not in want: continue
        report[b['slug']] = do_book(src, b)
        d = os.path.join(ROOT, 'chos-byung', b['slug'])
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.md'), 'w', encoding='utf-8').write(page(b))
    json.dump(report, open('/tmp/chos-byung-report.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
