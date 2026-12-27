"""Command recognition. Synthetic: Piper speaks every command phrase, with and without noise. Real: FLEURS read speech
that contains no command, to count false triggers.
Usage: evaluate_speech.py voices ar|en | ar | en | real FLEURS_FOLDER   (the first form only prepares audio; parts merge into results/speech.json)"""
import csv, json, random, statistics, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np
from basir import intents, speech


SHOWN = {'خلصت', 'أعد التعليمات', 'ساعدني', 'تأكد منها', 'توقف', 'كمّل', 'am i done', 'repeat the instructions', 'help me', 'check it', 'pause', 'continue'}


def resample(x, sr): return np.interp(np.arange(0, len(x), sr / 16000), np.arange(len(x)), x).astype(np.float32)


def main():
    import io, wave
    part = sys.argv[1]; V, R = speech.Voice(), speech.Recognizer()
    phrases = lambda lang: (lambda P: [x for x in P if x[1] in SHOWN] + random.Random(1).sample([x for x in P if x[1] not in SHOWN], 16))([(i, p) for i, d in intents.PHRASES.items() for p in d[lang]])
    if part == 'voices': return print(len([V.wav(p, sys.argv[2]) for _, p in phrases(sys.argv[2])]), 'phrases ready')
    assert R.load(), R.state
    rng = np.random.default_rng(0); out = dict(model='faster-whisper-small', device=R.state, synthetic={}, fleurs_false_triggers={}); times = []; wrong = []
    for lang in [part] if part in ('ar', 'en') else []:
        P = phrases(lang)
        for snr in (None, 10):
            ok = danger = shown = 0
            for i, p in P:
                with wave.open(io.BytesIO(V.wav(p, lang))) as w: x = resample(np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768, w.getframerate())
                x = np.pad(x, 4000)
                if snr: x = (x + rng.normal(0, np.sqrt((x ** 2).mean() / 10 ** (snr / 10)), x.shape)).astype(np.float32)
                t, ms = R.transcribe(x, lang); g = intents.match(t, lang)[0]; times.append(ms); ok += g == i; shown += g == i and p in SHOWN; danger += g not in (i, 'unknown')
                if g != i: wrong.append(dict(lang=lang, snr=snr, said=p, want=i, heard=t, got=g))
            out['synthetic'][f"{lang} {'clean' if snr is None else f'{snr} dB noise'}"] = dict(correct=f'{ok}/{len(P)}', wrong_command=danger, not_understood=len(P) - ok - danger, phrases_shown_on_screen=f'{shown}/{sum(p in SHOWN for _, p in P)}')
    if part == 'real':
        for lang, loc in dict(ar='ar_eg', en='en_us').items():
            hit = n = 0
            for f in sorted((Path(sys.argv[2]) / loc / 'wav').glob('*.wav'))[:50]:
                import soundfile as sf
                x, sr = sf.read(f, dtype='float32'); x = resample(x, sr)[:16000 * 5]          # the browser never sends more than a few seconds
                text, ms = R.transcribe(x, lang); g = intents.match(text, lang)[0]; times.append(ms); n += 1; hit += g != 'unknown'
            out['fleurs_false_triggers'][lang] = f'{hit}/{n}'
    ms = dict(p50=round(statistics.median(times)), p95=round(sorted(times)[int(.95 * len(times))]))
    f = ROOT / 'results/speech.json'; old = json.loads(f.read_text('utf8')) if f.exists() else dict(synthetic={}, fleurs_false_triggers={}, ms={}, errors={})
    old['synthetic'] |= out['synthetic']; old['fleurs_false_triggers'] |= out['fleurs_false_triggers']; old['ms'][part] = ms; old['errors'][part] = wrong
    f.write_text(json.dumps(dict(model=out['model'], device=out['device']) | {k: v for k, v in old.items() if k not in ('model', 'device')}, ensure_ascii=False, indent=1), 'utf8')
    print(json.dumps(out | dict(ms=ms), ensure_ascii=False)); [print(w) for w in wrong]


if __name__ == '__main__': sys.stdout.reconfigure(encoding='utf8'); main()
