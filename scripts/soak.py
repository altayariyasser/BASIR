"""Runs sessions back to back and watches memory, delay and errors. Usage: soak.py MINUTES   (environment variables such as BASIR_REVIEWER apply)
Pictures are SYNTHETIC. Every session contains a wrong part, a hidden part and a correct part; a pass at the wrong time counts as a false approval."""
import asyncio, json, os, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import evaluate_workflow as W, httpx, psutil


async def main(minutes):
    srv = W.Server(Path(tempfile.mkdtemp(prefix='basir-soak-')), BASIR_REVIEWER=os.environ.get('BASIR_REVIEWER', ''), BASIR_LLM=os.environ.get('BASIR_LLM', '')); end = time.time() + minutes * 60; n = false = stuck = 0; lat, mem, asr = [], [], []; errors = []
    proc = psutil.Process(srv.p.pid); reviewer = bool(os.environ.get('BASIR_REVIEWER'))
    try:
        while time.time() < end and len(errors) < 20:
            try:
                async with W.Trainee(srv, ('ar', 'en')[n % 2]) as t:
                    await t.show('Y', s=2.2); await t.show('B', s=1.4, hand='front'); false += t.state['cur'] != 0 or t.step(0) == 'VERIFIED'
                    r = await t.voice(('أعد التعليمات', 'Repeat the instructions')[n % 2]); asr.append(r['ms'] or -1)
                    if not await t.show('B', s=12 if reviewer else 5, until=lambda: t.state['cur'] == 1): stuck += 1
                    elif not await t.show('B', 'Y', s=12 if reviewer else 5, until=lambda: t.state['status'] == 'review'): stuck += 1
                    lat += t.lat
            except Exception as e: errors.append(repr(e)[:200])
            n += 1; rss = sum(p.memory_info().rss for p in [proc, *proc.children(recursive=True)]) / 2**20
            g = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True).stdout.strip()
            mem.append((round(time.time()), round(rss), int(g.splitlines()[0]) if g else None, round(psutil.virtual_memory().available / 2**20)))
        h = httpx.get(srv.url + '/api/health').json()
    finally: srv.stop()
    lat.sort(); ok = [a for a in asr if a and a > 0]
    out = dict(data='SYNTHETIC', minutes=minutes, sessions=n, false_approvals=false, correct_work_not_passed=stuck, errors=errors, picture_to_answer_ms=dict(p50=round(lat[len(lat) // 2]), p95=round(lat[int(len(lat) * .95)]), max=round(lat[-1])), speech_ms=dict(p50=round(sorted(ok)[len(ok) // 2]), max=round(max(ok))) if ok else None,
               server_memory_mib=dict(first=mem[min(2, len(mem) - 1)][1], last=mem[-1][1]), gpu_memory_mib_max=max((m[2] or 0) for m in mem), ram_free_mib_min=min(m[3] for m in mem), health=h, samples=mem[::max(1, len(mem) // 200)])
    (W.ROOT / f"results/soak_{'reviewer' if reviewer else 'plain'}.json").write_text(json.dumps(out, indent=1), 'utf8'); print(json.dumps({k: v for k, v in out.items() if k != 'samples'}, indent=1))
    sys.exit(1 if false or errors else 0)


if __name__ == '__main__': asyncio.run(main(float(sys.argv[1])))
