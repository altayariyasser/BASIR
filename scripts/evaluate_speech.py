"""Command recognition. Synthetic: Piper speaks every command phrase, with and without noise. Real: FLEURS read speech
that contains no command, to count false triggers (path to a FLEURS folder as the first argument, optional)."""
import csv, json, random, statistics, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np
from basir import intents, speech


def resample(x, sr): return np.interp(np.arange(0, len(x), sr / 16000), np.arange(len(x)), x).astype(np.float32)


def main():
    import io, wave
    V, R = speech.Voice(), speech.Recognizer(); assert R.load(), R.state
    rng = np.random.default_rng(0); out = dict(model='faster-whisper-small int8 on the processor', synthetic={}, fleurs_false_triggers={}); times = []; wrong = []
    for lang in ('ar', 'en'):
        P = [(i, p) for i, d in intents.PHRASES.items() for p in d[lang]]
        P = random.Random(1).sample(P, min(len(P), 24))
        for snr in (None, 10):
            ok = danger = 0
            for i, p in P:
                with wave.open(io.BytesIO(V.wav(p, lang))) as w: x = resample(np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768, w.getframerate())
                x = np.pad(x, 4000)
                if snr: x = (x + rng.normal(0, np.sqrt((x ** 2).mean() / 10 ** (snr / 10)), x.shape)).astype(np.float32)
                t, ms = R.transcribe(x, lang); g = intents.match(t, lang)[0]; times.append(ms); ok += g == i; danger += g not in (i, 'unknown')
                if g != i: wrong.append(dict(lang=lang, snr=snr, said=p, want=i, heard=t, got=g))
            out['synthetic'][f"{lang} {'clean' if snr is None else f'{snr} dB noise'}"] = dict(correct=f'{ok}/{len(P)}', wrong_command=danger, not_understood=len(P) - ok - danger)
    if len(sys.argv) > 1:
        for lang, loc in dict(ar='ar_eg', en='en_us').items():
            hit = n = 0
            for f in sorted((Path(sys.argv[1]) / loc / 'wav').glob('*.wav'))[:12]:
                import soundfile as sf
                x, sr = sf.read(f, dtype='float32'); x = resample(x, sr)[:16000 * 5]          # the browser never sends more than a few seconds
                g = intents.match(R.transcribe(x, lang)[0], lang)[0]; n += 1; hit += g != 'unknown'
            out['fleurs_false_triggers'][lang] = f'{hit}/{n}'
    out['ms'] = dict(p50=round(statistics.median(times)), p95=round(sorted(times)[int(.95 * len(times))])); out['errors'] = wrong
    (ROOT / 'results/speech.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), 'utf8'); print(json.dumps({k: v for k, v in out.items() if k != 'errors'}, ensure_ascii=False)); [print(w) for w in wrong[:40]]


if __name__ == '__main__': main()
