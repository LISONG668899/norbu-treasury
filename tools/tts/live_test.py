# 在线检查：用 Chromium 打开正式网站的一篇经文，点朗读按钮，看能否念起来。
# 结果写进 tools/tts/live.json，截图 tools/tts/live.png。
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://www.lotustrove.org/t/dpe-tshogs/druk-chos-mdzod/ka/01'
HERE = Path(__file__).parent
res = {'url': URL, 'time': time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}
with sync_playwright() as p:
    b = p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    pg = b.new_page(viewport={'width': 412, 'height': 860}, device_scale_factor=2)
    logs = []
    pg.on('console', lambda m: logs.append(m.type + ': ' + m.text[:300]))
    pg.on('pageerror', lambda e: logs.append('pageerror: ' + str(e)[:300]))
    r = pg.goto(URL, wait_until='networkidle', timeout=90000)
    res['status'] = r.status
    res['headers'] = {k: v for k, v in r.headers.items() if k.startswith('cross-origin')}
    res['isolated'] = pg.evaluate('self.crossOriginIsolated')
    pg.wait_for_selector('.pk-tts-main', timeout=30000)
    t0 = time.time()
    pg.click('.pk-tts-main')
    states = []
    for _ in range(240):
        st = pg.evaluate("(document.querySelector('.pk-tts')||{}).className || ''")
        if not states or states[-1][1] != st:
            states.append([round(time.time() - t0, 1), st])
        if 'playing' in st:
            break
        time.sleep(0.5)
    res['states'] = states
    time.sleep(12)
    res['after_12s'] = pg.evaluate("""() => {
      const a = [...document.querySelectorAll('audio')]
      const hl = (globalThis.CSS && CSS.highlights && CSS.highlights.get('pk-tts'))
      let txt = ''
      if (hl) for (const r of hl) txt = r.toString()
      return { cls: document.querySelector('.pk-tts').className, highlight: txt.slice(0, 120) }
    }""")
    pg.screenshot(path=str(HERE / 'live.png'))
    # 第二次（模型已在浏览器缓存里）
    pg.click('.pk-tts-stop')
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('.pk-tts-main')
    t0 = time.time()
    pg.click('.pk-tts-main')
    for _ in range(120):
        if 'playing' in pg.evaluate("document.querySelector('.pk-tts').className"):
            res['second_start_s'] = round(time.time() - t0, 1)
            break
        time.sleep(0.25)
    res['console'] = logs[-15:]
    b.close()
(HERE / 'live.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), 'utf-8')
print(json.dumps(res, ensure_ascii=False))
