# ============================================================
# 藏文朗读模型：Meta MMS 康区藏语 facebook/mms-tts-khg（VITS，16 kHz，CC-BY-NC 4.0，非商用可用）
# 在 GitHub Actions 里运行（.github/workflows/tts-model.yml）：
#   1. 用 PyTorch 合成 samples.json 里的经文、论典、道歌、咒语四段 → MP3（试听、对照用）
#   2. 导出成 ONNX（原版 114 MB；全量化 38 MB；声码器不量化、其余量化 73 MB——浏览器里全量化的整数卷积很慢，
#      实测 73 MB 这种与原版一样快，网站用它），读者浏览器下载后在本机合成（经文页的朗读按钮）
#   3. 用 ONNX 再合成一遍，核对时长与 PyTorch 一致
# 全部上传到 R2 存储桶 lotustrove-texts 的 models/mms-tts-khg/ 下，由 functions/models/[[path]].js 提供下载。
# 结果写进 tools/tts/report.json，提交回仓库。
# ============================================================
import json, os, subprocess, sys, time, traceback
from pathlib import Path

import boto3

MODEL_ID = os.environ.get('TTS_MODEL', 'facebook/mms-tts-khg')
TAG = MODEL_ID.split('/')[-1]            # mms-tts-khg
PREFIX = f'models/{TAG}/'
HERE = Path(__file__).parent
OUT = Path('/tmp/tts'); OUT.mkdir(exist_ok=True)
report = {'time': time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime()), 'model': MODEL_ID, 'steps': {}}

s3 = boto3.client(
    's3', region_name='auto',
    endpoint_url=f"https://{os.environ['CLOUDFLARE_ACCOUNT_ID']}.r2.cloudflarestorage.com",
    aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'],
    aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'],
)
BUCKET = os.environ.get('BUCKET', 'lotustrove-texts')
TYPES = {'.mp3': 'audio/mpeg', '.json': 'application/json', '.onnx': 'application/octet-stream'}


def put(local: Path, key: str):
    s3.upload_file(str(local), BUCKET, key, ExtraArgs={'ContentType': TYPES.get(local.suffix, 'application/octet-stream')})
    return key


def to_mp3(wav: Path) -> Path:
    mp3 = wav.with_suffix('.mp3')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(wav), '-ac', '1', '-b:a', '64k', str(mp3)], check=True)
    return mp3


def step(name):
    def deco(f):
        try:
            report['steps'][name] = {'ok': True, **(f() or {})}
        except Exception as e:
            report['steps'][name] = {'ok': False, 'error': repr(e), 'trace': traceback.format_exc()[-3000:]}
        print(name, json.dumps(report['steps'][name], ensure_ascii=False)[:2000], flush=True)
        return f
    return deco


samples = json.loads((HERE / 'samples.json').read_text('utf-8'))
state = {}


@step('pytorch')
def _():
    import torch, soundfile as sf
    from transformers import VitsModel, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(MODEL_ID)
    model = VitsModel.from_pretrained(MODEL_ID).eval()
    info = {
        'is_uroman': bool(getattr(tok, 'is_uroman', False)),
        'normalize': bool(getattr(tok, 'normalize', False)),
        'add_blank': bool(getattr(tok, 'add_blank', False)),
        'pad_token': tok.pad_token,
        'sampling_rate': model.config.sampling_rate,
        'vocab_size': len(tok.get_vocab()),
        'files': {}, 'seconds': {},
    }
    if info['is_uroman']:
        raise RuntimeError('this model needs uroman romanization; the browser code does not support it')
    torch.manual_seed(0)
    for name, text in samples.items():
        inputs = tok(text, return_tensors='pt')
        with torch.no_grad():
            wav = model(**inputs).waveform[0].numpy()
        p = OUT / f'{name}.wav'
        sf.write(p, wav, model.config.sampling_rate)
        info['files'][name] = put(to_mp3(p), f'{PREFIX}samples/{name}.mp3')
        info['seconds'][name] = round(len(wav) / model.config.sampling_rate, 1)
    state['tok'], state['model'], state['info'] = tok, model, info
    return info


@step('onnx')
def _():
    import numpy as np, onnxruntime as ort, soundfile as sf, torch
    import torch.nn.utils.parametrize as P
    from onnxruntime.quantization import quantize_dynamic, QuantType
    tok, model, info = state['tok'], state['model'], state['info']
    d = OUT / 'onnx'; d.mkdir(exist_ok=True)
    fp32 = d / 'model.onnx'
    # 先把 weight-norm 折叠进权重，卷积层才能量化
    for m in model.modules():
        try:
            if P.is_parametrized(m, 'weight'):
                P.remove_parametrizations(m, 'weight')
            elif hasattr(m, 'weight_g'):
                torch.nn.utils.remove_weight_norm(m)
        except Exception:
            pass

    class W(torch.nn.Module):
        def __init__(s, m): super().__init__(); s.m = m
        def forward(s, input_ids, attention_mask): return s.m(input_ids=input_ids, attention_mask=attention_mask).waveform

    ids = tok('ཀ་ཁ་ག', return_tensors='pt')
    torch.onnx.export(W(model), (ids['input_ids'], ids['attention_mask']), str(fp32),
                      input_names=['input_ids', 'attention_mask'], output_names=['waveform'],
                      dynamic_axes={'input_ids': {1: 'n'}, 'attention_mask': {1: 'n'}, 'waveform': {1: 'samples'}},
                      opset_version=17, dynamo=False)
    q8 = d / 'model_q8.onnx'
    quantize_dynamic(str(fp32), str(q8), weight_type=QuantType.QUInt8,
                     op_types_to_quantize=['MatMul', 'Gather', 'Conv', 'ConvTranspose'])
    # 另一种：声码器（decoder，HiFi-GAN）保持原精度，其余量化——浏览器里整数卷积很慢，看看哪种更合算
    import onnx
    g = onnx.load(str(fp32))
    dec = [n.name for n in g.graph.node if '/decoder/' in n.name]
    q8d = d / 'model_q8d.onnx'
    quantize_dynamic(str(fp32), str(q8d), weight_type=QuantType.QUInt8,
                     op_types_to_quantize=['MatMul', 'Gather', 'Conv', 'ConvTranspose'], nodes_to_exclude=dec)
    out = {'files': {}, 'sizes_mb': {}, 'seconds': {}, 'ms': {}, 'decoder_nodes': len(dec)}
    for f in (fp32, q8, q8d):
        sess = ort.InferenceSession(str(f))
        for name, txt in samples.items():
            enc = tok(txt, return_tensors='np')
            t0 = time.time()
            wav = sess.run(None, {'input_ids': enc['input_ids'].astype(np.int64),
                                  'attention_mask': enc['attention_mask'].astype(np.int64)})[0].reshape(-1)
            out['ms'][f'{f.stem}-{name}'] = round((time.time() - t0) * 1000)
            out['seconds'][f'{f.stem}-{name}'] = round(len(wav) / info['sampling_rate'], 1)
            if name == 'sutra':
                p = OUT / f'onnx-{f.stem}.wav'
                sf.write(p, wav, info['sampling_rate'])
                out['files'][f.stem] = put(to_mp3(p), f'{PREFIX}samples/onnx-{f.stem}-sutra.mp3')
        out['sizes_mb'][f.name] = round(f.stat().st_size / 1e6, 1)
        put(f, PREFIX + f.name)
    meta = {
        'model': MODEL_ID, 'license': 'CC-BY-NC-4.0',
        'sampling_rate': info['sampling_rate'], 'normalize': info['normalize'], 'add_blank': info['add_blank'],
        # add_blank：每个字符前后插入的“空白”编号（取分词器实际插入的那个）
        'pad_id': tok('ཀ')['input_ids'][0] if info['add_blank'] else None,
        'vocab': tok.get_vocab(),
        'files': {'fp32': 'model.onnx', 'q8': 'model_q8.onnx', 'q8d': 'model_q8d.onnx'},
        'use': os.environ.get('TTS_USE', 'q8d'),
        'version': time.strftime('%Y%m%d%H%M', time.gmtime()),
    }
    # 浏览器端的分词要与 Python 一致：把几段样本的 input_ids 记下来，供核对
    meta['check'] = {k: tok(v)['input_ids'] for k, v in samples.items()}
    mp = d / 'meta.json'; mp.write_text(json.dumps(meta, ensure_ascii=False), 'utf-8')
    put(mp, PREFIX + 'meta.json')
    out['pad_id'] = meta['pad_id']
    return out


@step('js-tokenizer')
def _():
    # 用与浏览器完全相同的分词代码（public/tts-bo-worker.js 里的 tokenize）核对
    r = subprocess.run(['node', str(HERE / 'check_tokenizer.mjs'), str(OUT / 'onnx' / 'meta.json'), str(HERE / 'samples.json')],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError(r.stdout[-1500:] + r.stderr[-1500:])
    return {'stdout': r.stdout[-800:]}


@step('onnxruntime-web')
def _():
    r = subprocess.run(['node', str(HERE / 'check_ort.mjs'), str(OUT / 'onnx' / 'model_q8.onnx'),
                        str(OUT / 'onnx' / 'meta.json'), str(HERE / 'samples.json')],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(r.stdout[-1500:] + r.stderr[-1500:])
    return {'stdout': r.stdout[-1500:]}


@step('browser-worker')
def _():
    r = subprocess.run([sys.executable, str(HERE / 'browser_test.py')], capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError(r.stdout[-1500:] + r.stderr[-2500:])
    return json.loads(r.stdout.strip().splitlines()[-1])


(HERE / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), 'utf-8')
print('done')
