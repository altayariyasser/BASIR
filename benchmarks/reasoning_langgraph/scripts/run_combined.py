"""Experiment 10: language model with vision, speech recognition, search and speech synthesis all loaded.
Usage: run_combined.py SPEECH_ENV_DIR MODEL [GPU|CPU] [--on-demand]"""
import json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT)]
from models.clients import make, Sampler, vram, REPO
from models.schemas import parse
from graph.agent import messages, JSON_SYS
from evaluators.score import load, pct
env, key, dev = Path(sys.argv[1]), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] in ('GPU', 'CPU') else 'GPU'; lazy = '--on-demand' in sys.argv
data = load(); ids = ['test_A01', 'test_B02', 'test_C04', 'test_D01', 'test_E04', 'test_L02', 'test_M01', 'test_A06', 'test_B07', 'test_D07']
W = REPO / '.cache/combined'; W.mkdir(exist_ok=True, parents=True); c = make(key); log = (REPO / '.cache/logs/companions.log').open('w')
with Sampler() as smp:
    p = subprocess.Popen([str(env / '.venv-main/Scripts/python.exe'), str(ROOT / 'scripts/companions.py'), str(env / '.cache'), dev], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, encoding='utf8')
    def low(): c.stop(); p.kill()
    smp.on_low = low
    def call(**k): p.stdin.write(json.dumps(k) + '\n'); p.stdin.flush(); return json.loads(p.stdout.readline())
    out = dict(model=key, speech_device=dev, on_demand=lazy, turns=[])
    try:
        out['companions'] = json.loads(p.stdout.readline()); out['vram_after_companions_mib'] = vram()
        if not lazy: out['llm_load_s'] = c.start(); out['llm_info'] = c.info()
        for i in ids: call(op='make', text=data[i]['state']['user_speech'], lang='en' if data[i]['language'] == 'en' else 'ar', path=str(W / f'{i}.wav'))
        call(op='asr', path=str(W / f'{ids[0]}.wav'), lang='ar'); 
        if not lazy: c.chat(messages(JSON_SYS, data[ids[0]]['state'] | dict(warmup=1)))
        call(op='camera', on=True); n = 3 if not lazy else 1
        for rep in range(n):
            for i in ids if not lazy else ids[:4]:
                x = data[i]; l = 'en' if x['language'] == 'en' else 'ar'; t = time.perf_counter(); a = call(op='asr', path=str(W / f'{i}.wav'), lang=l); load_ms = 0
                if lazy: load_ms = c.start() * 1000
                r = c.chat(messages(JSON_SYS, x['state'] | dict(user_speech=a['text']))); d, _, e = parse(r['text']); s = call(op='tts', text=(d or {}).get('response') or 'لحظة من فضلك', lang=l)
                out['turns'].append(dict(id=i, rep=rep, asr_ms=a['asr_ms'], embed_ms=a['embed_ms'], load_ms=load_ms, llm_ms=r['total_ms'], ttft_ms=r['ttft_ms'], gen_tps=r.get('gen_tps'), tts_ms=s['tts_ms'], first_audio_ms=(time.perf_counter() - t) * 1000, heard=a['text'], decision=d and d['decision'], correct=bool(d) and d['decision'] == x['expected_decision'], error=r['error']))
                if lazy: c.stop()
        out['camera'] = call(op='camera', on=False)
    except Exception as e: out['failure'] = repr(e)[:300]
    finally: c.stop(); p.kill(); p.wait()
out['resources'] = smp.summary(); T = out['turns']
if T: out['summary'] = {k: dict(median=pct([t[k] for t in T], .5), p95=pct([t[k] for t in T], .95)) for k in ('asr_ms', 'embed_ms', 'load_ms', 'llm_ms', 'tts_ms', 'first_audio_ms', 'gen_tps')} | dict(turns=len(T), correct=sum(t['correct'] for t in T), errors=sum(bool(t['error']) for t in T))
D = ROOT / 'results/raw/combined'; D.mkdir(exist_ok=True); (D / f'{key}_{dev.lower()}{"_ondemand" if lazy else ""}.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), 'utf8')
print(key, dev, 'on-demand' if lazy else 'resident', json.dumps(out.get('summary')), out.get('camera'), out['resources'], out.get('failure'))
