"""Fasee7 Najdi (voice A) with nothing else loaded: memory, first sound and real-time factor. Usage: run_tts_alone.py SPEECH_ENV_DIR [compile]   compile: test only the compiled version and add it to the saved file"""
import json, sys, time
import run_combined_v2 as R
R.prepare(); T = ['لحظة، السهم على الجهة الغلط. لفه لجهة المروحة.', 'تمام، الخطوة مكتملة.', 'السلك ما يزيد طوله عن مترين.', 'ورني القطعة بوضوح من قريب.', 'باقي خطوة قبل هذي، ركب القاعدة أول وبعدها كمل.']; out = []
for steps, kv, extra in ([(10, 1024, ['compile'])] if 'compile' in sys.argv else [(10, 1024, []), (25, 1024, []), (10, 0, [])]):
    v = R.vram()
    with R.Sampler() as s:
        p = R.Proc('.venv-voxcpm/Scripts/python.exe', [R.ROOT / 'scripts/tts_fasee7.py', R.ENV / '.cache', steps, kv, *extra], 'tts_alone'); s.on_low = p.stop
        try: ready = p.wait(); rows = [p(text=t) | dict(text=t, rep=r) for r in range(3) for t in T]; err = None
        except Exception as e: ready, rows, err = p.ready, [], repr(e)[:300]
        finally: p.stop()
    m = lambda k, q=.5: R.pct([r[k] for r in rows], q); q = dict(steps=steps, compiled=bool(extra), kv_length=kv or 'default', ready=ready, error=err, first_chunk_ms=m('first_chunk_ms'), first_chunk_p95_ms=m('first_chunk_ms', .95), gapless_start_ms=m('gapless_start_ms'), rtf=m('rtf'), rows=rows, resources=s.summary()) if rows else dict(steps=steps, compiled=bool(extra), kv_length=kv, error=err)
    out.append(q); print({k: v for k, v in q.items() if k != 'rows'}, flush=True); time.sleep(3)
D = R.ROOT / 'results/combined'; D.mkdir(exist_ok=True); F = D / 'fasee7_alone.json'; out = (json.loads(F.read_text('utf8')) if 'compile' in sys.argv else []) + out; F.write_text(json.dumps(out, ensure_ascii=False, indent=1), 'utf8')
