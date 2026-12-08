# 在真浏览器（Chromium）里跑经文页用的合成线程 public/tts/bo-worker.js，
# 模型取自本次导出的文件，确认能下载、能合成，记下速度。
ISOLATE = True
import http.server, json, shutil, socketserver, sys, threading, time
from pathlib import Path

root = Path('/tmp/tts/www')
shutil.rmtree(root, ignore_errors=True)
shutil.copytree(Path(__file__).parents[2] / 'public' / 'tts', root / 'tts')
import os
print('cpus', os.cpu_count(), file=sys.stderr)
(root / 'models').mkdir(parents=True)
shutil.copytree('/tmp/tts/onnx', root / 'models' / 'mms-tts-khg')
samples = json.loads((Path(__file__).parent / 'samples.json').read_text('utf-8'))
(root / 'index.html').write_text('<!doctype html><meta charset="utf-8"><body>test</body>', 'utf-8')


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=str(root), **k)
    def log_message(s, *a): pass
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm'}
    def end_headers(s):
        if ISOLATE:
            s.send_header('Cross-Origin-Opener-Policy', 'same-origin')
            s.send_header('Cross-Origin-Embedder-Policy', 'credentialless')
        super().end_headers()


srv = socketserver.ThreadingTCPServer(('127.0.0.1', 8765), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

from playwright.sync_api import sync_playwright
JS = '''async ([texts, variant]) => {
  const w = new Worker('/tts/bo-worker.js', { type: 'module' })
  const log = []
  const wait = (pred) => new Promise((res, rej) => {
    w.onmessage = (e) => { const m = e.data; if (m.type === 'progress') return; if (m.type === 'error') rej(m.message); else if (pred(m)) res(m) }
    w.onerror = (e) => rej('worker error ' + (e.message || ''))
  })
  let t0 = performance.now()
  w.postMessage({ type: 'init', variant })
  await wait((m) => m.type === 'ready')
  log.push(variant + (self.crossOriginIsolated ? ' isolated' : ' single') + ' ready ' + Math.round(performance.now() - t0) + ' ms')
  for (const [k, text] of texts) {
    t0 = performance.now()
    w.postMessage({ type: 'synth', id: 1, text })
    const m = await wait((m) => m.type === 'audio')
    log.push(k + ' ' + text.length + ' chars → ' + m.seconds.toFixed(1) + ' s audio in ' + Math.round(performance.now() - t0) + ' ms')
  }
  // 第二次载入应直接取浏览器缓存
  return log
}'''
segs = []
for k, v in samples.items():
    first = v.split('།')[0] + '།'
    segs.append([k, first])
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.goto('http://127.0.0.1:8765/index.html')
    out = []
    for iso in (True, False):
        ISOLATE = iso
        for variant in ['q8', 'q8d', 'fp32']:
            pg.goto('http://127.0.0.1:8765/index.html?' + variant + str(iso))
            out += pg.evaluate(JS, [segs, variant])
    print(json.dumps({'log': out, 'console_errors': errs[:5]}, ensure_ascii=False))
    b.close()
srv.shutdown()
