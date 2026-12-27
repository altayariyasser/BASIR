"""Build comparison charts (PNG) and results tables (Markdown) from results/*.json.

Usage (from benchmarks/laptop_4gb): python reports/make_report.py
Writes reports/*.png and reports/tables.md. REPORT.md is written by hand and links both.
"""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

import os
RDIR = os.environ.get('BASIR_RESULTS_DIR', 'results')
R = Path(__file__).resolve().parent.parent / RDIR
# charts/tables for another machine go to reports/<results dir>/
HERE = Path(__file__).resolve().parent / ('' if RDIR == 'results' else RDIR)
HERE.mkdir(exist_ok=True)
SERIES = ['#257de0', '#f47230', '#00b894']          # validated categorical slots 1-3 (light)
TEXT, TEXT2, GRID = '#191919', '#666666', '#e6e6e6'
plt.rcParams.update({'font.size': 10, 'axes.edgecolor': GRID, 'axes.labelcolor': TEXT2, 'xtick.color': TEXT2,
                     'ytick.color': TEXT2, 'axes.titlecolor': TEXT, 'axes.titlesize': 11, 'axes.titleweight': 'bold',
                     'axes.spines.top': False, 'axes.spines.right': False, 'figure.facecolor': 'white',
                     'axes.facecolor': 'white', 'axes.grid': True, 'axes.grid.axis': 'y', 'grid.color': GRID,
                     'axes.axisbelow': True, 'legend.frameon': False})


def load(name):
    p = R / f'{name}.json'
    return json.loads(p.read_text('utf8'))['rows'] if p.exists() else []


def grouped(ax, groups, series, values, fmt='{:.2f}', ylabel=''):
    """values[s][g]; one bar per series inside each group, 2px gap, direct value labels."""
    n = len(series); w = 0.8 / n; x = np.arange(len(groups))
    for i, s in enumerate(series):
        v = [values[s].get(g) for g in groups]
        pos = x - 0.4 + w * (i + 0.5)
        bars = ax.bar(pos, [0 if a is None else a for a in v], w, color=SERIES[i], label=s, edgecolor='white', linewidth=2)
        for b, a in zip(bars, v):
            ax.annotate('n/a' if a is None else fmt.format(a), (b.get_x() + b.get_width() / 2, b.get_height()),
                        ha='center', va='bottom', fontsize=8, color=TEXT2, xytext=(0, 2), textcoords='offset points')
    ax.set_xticks(x, groups); ax.set_ylabel(ylabel)
    ax.legend(loc='upper left', bbox_to_anchor=(0, -0.12), ncol=n)


def savefig(fig, name):
    fig.tight_layout(); fig.savefig(HERE / name, dpi=150); plt.close(fig)


md = []


def table(rows, cols, title):
    if not rows: return
    md.append(f'\n### {title}\n\n| ' + ' | '.join(cols) + ' |\n|' + '---|' * len(cols))
    for r in rows:
        cells = []
        for c in cols:
            v = r.get(c)
            cells.append(f'{v:.3f}' if isinstance(v, float) else ('' if v is None else str(v)))
        md.append('| ' + ' | '.join(cells) + ' |')


# ---------------- vision ----------------
names = {'dino': 'DINOv2 Small', 'mobile': 'MobileNetV3 Large', 'eff': 'EfficientNet-B0'}
vis = [r for k in names for r in load(f'vision_{k}')]
if vis:
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for ax, (metric, label, fmt) in zip(axes, [('median_ms', 'Encoder latency, median ms (batch 1, fp16)', '{:.1f}'),
                                               ('peak_alloc_MiB', 'Peak allocated VRAM, MiB', '{:.0f}')]):
        v = [r[metric] for r in vis]
        bars = ax.bar([names[r['model_key']] for r in vis], v, color=SERIES[:len(vis)], edgecolor='white', linewidth=2)
        for b, a in zip(bars, v): ax.annotate(fmt.format(a), (b.get_x() + b.get_width() / 2, a), ha='center', va='bottom', fontsize=8, color=TEXT2)
        ax.set_title(label, loc='left')
    savefig(fig, 'vision.png')
    table(vis, ['model_id', 'macro_f1', 'accuracy', 'incorrect_recall', 'false_completion_rate', 'median_ms', 'p95_ms', 'n', 'peak_alloc_MiB', 'load_s'],
          'Vision - frozen encoder + logistic regression (SYNTHETIC smoke test)')

# ---------------- classification ----------------
cls = {names[e]: load(f'classification_{e}') for e in names}
if any(cls.values()):
    heads = ['single_frame_logreg', 'recent_vote', 'random_forest', 'mlp', 'gru']
    short = dict(zip(heads, ['single-frame\nLR', 'recent vote\n(k=3)', 'random\nforest', 'MLP', 'causal\nGRU']))
    for metric, label, fmt, fname, top in [
            ('attempt_false_completion_rate', 'Open attempts wrongly accepted, val-gated (lower is safer)', '{:.3f}', 'classification_false_completion.png', None),
            ('macro_f1', 'Frame macro F1, val-gated (higher is better)', '{:.2f}', 'classification_f1.png', 1.1)]:
        vals = {e: {short[h]: next((r[metric] for r in rows if r['head'] == h and r['acceptance'] == 'val_gate'), None) for h in heads}
                for e, rows in cls.items() if rows}
        fig, ax = plt.subplots(figsize=(9, 3.6)); grouped(ax, list(short.values()), list(vals), vals, fmt)
        ax.set_ylim(0, top or max(0.05, 1.25 * max(v or 0 for d in vals.values() for v in d.values())))
        ax.set_title(label + ' - SYNTHETIC', loc='left'); ax.tick_params(axis='x', labelsize=8)
        savefig(fig, fname)
for enc in names:
    table(load(f'classification_{enc}'), ['head', 'acceptance', 'tau', 'macro_f1', 'false_completion_rate', 'attempt_false_completion_rate',
                                          'mistakes_missed', 'detect_delay_frames_mean', 'head_median_ms'],
          f'Classification heads on {names[enc]} features (SYNTHETIC)')

# ---------------- ASR ----------------
anames = {'base': 'Whisper Base', 'small': 'Whisper Small', 'qasr': 'Qwen3-ASR-0.6B'}
asr = {k: [r for r in load(f'asr_{k}') if isinstance(r.get('WER'), float)] for k in anames}
if any(asr.values()):
    groups = ['ar clean', 'ar 10dB', 'en clean', 'en 10dB']
    vals = {anames[k]: {f"{r['lang']} {'clean' if r['snr_db'] == 'clean' else str(r['snr_db']) + 'dB'}": r['WER'] for r in rows if r['set'].startswith('FLEURS')}
            for k, rows in asr.items() if rows}
    fig, ax = plt.subplots(figsize=(8, 3.6)); grouped(ax, groups, list(vals), vals, '{:.2f}')
    ax.set_title('FLEURS word error rate (real read speech, 100 utt/lang; lower is better)', loc='left'); savefig(fig, 'asr_wer.png')
    groups = ['ar clean', 'ar 20dB', 'ar 10dB', 'ar 5dB', 'en clean', 'en 20dB', 'en 10dB', 'en 5dB']
    vals = {anames[k]: {f"{r['lang']} {'clean' if r['snr_db'] == 'clean' else str(r['snr_db']) + 'dB'}": r['command_accuracy'] for r in rows if 'commands' in r['set']}
            for k, rows in asr.items() if rows}
    fig, ax = plt.subplots(figsize=(10, 3.6)); grouped(ax, groups, list(vals), vals, '{:.2f}')
    ax.set_title('Command accuracy on SYNTHETIC Piper-spoken commands (12 trials per bar)', loc='left'); ax.tick_params(axis='x', labelsize=8)
    savefig(fig, 'asr_commands.png')
    vals = {anames[k]: {r['lang']: r['RTF'] for r in rows if r['set'].startswith('FLEURS') and r['snr_db'] == 'clean' and r.get('latency_valid', True)}
            for k, rows in asr.items() if rows}
    fig, ax = plt.subplots(figsize=(6, 3.4)); grouped(ax, ['ar', 'en'], list(vals), vals, '{:.3f}')
    ax.set_title("ASR real-time factor, clean FLEURS (lower is faster; n/a = invalid timing)", loc='left'); savefig(fig, 'asr_rtf.png')
    for k, rows in asr.items():
        table(rows, ['set', 'lang', 'snr_db', 'utterances', 'WER', 'CER', 'command_accuracy', 'RTF', 'median_ms', 'p95_ms', 'peak_alloc_MiB', 'precision'],
              f'ASR - {anames[k]}')

# ---------------- TTS ----------------
tts = load('tts_piper_ar') + load('tts_piper_en')
sil = load('tts_silma')
if tts or sil:
    vals = {'Piper (CPU)': {r['model_key']: r['RTF'] for r in tts}, 'SILMA 150M (GPU)': {r['lang']: r['RTF'] for r in sil}}
    fig, ax = plt.subplots(figsize=(6, 3.4)); grouped(ax, ['ar', 'en'], list(vals), vals, '{:.3f}')
    ax.set_title('TTS real-time factor (lower is faster; devices differ)', loc='left'); savefig(fig, 'tts_rtf.png')
    table([dict(r, lang=r['model_key']) for r in tts] + sil, ['model_id', 'lang', 'device', 'precision', 'n', 'median_ms', 'p95_ms', 'first_audio_median_ms',
                                                              'audio_s', 'RTF', 'peak_alloc_MiB'], 'TTS - matching 6-instruction set')
legacy = [json.loads((R / f'{k}.json').read_text('utf8'))[0] for k in ('ar', 'en') if (R / f'{k}.json').exists()]
table(legacy, ['model', 'device', 'n', 'median_ms', 'p95_ms', 'first_median_ms', 'audio_s', 'RTF'],
      'TTS - preliminary Piper run (3 instructions x4, use_tashkeel=False; preserved)')

# ---------------- embeddings ----------------
enames = {'e5': 'multilingual-e5-small', 'mini': 'MiniLM-L12-v2', 'qembed': 'Qwen3-Embedding-0.6B'}
emb = {k: load(f'embeddings_{k}') for k in enames}
if any(emb.values()):
    groups = ['en→en', 'ar→ar', 'en→ar', 'ar→en']
    for metric, title, fname in [('MRR', 'Retrieval MRR, 12 questions x 16 candidates (higher is better)', 'embeddings_mrr.png'),
                                 ('R1', 'Recall@1 (higher is better)', 'embeddings_r1.png')]:
        vals = {enames[k]: {f"{r['query_lang']}→{r['passage_lang']}": r[metric] for r in rows} for k, rows in emb.items() if rows}
        fig, ax = plt.subplots(figsize=(8, 3.6)); grouped(ax, groups, list(vals), vals, '{:.2f}')
        ax.set_ylim(0, 1.12); ax.set_title(title, loc='left'); savefig(fig, fname)
    for k, rows in emb.items():
        table(rows, ['query_lang', 'passage_lang', 'R1', 'R5', 'MRR', 'ranks', 'median_ms', 'p95_ms', 'peak_alloc_MiB'], f'Embeddings - {enames[k]}')

(HERE / 'tables.md').write_text('# Generated result tables\n\nGenerated by `reports/make_report.py` from `results/*.json`.\n' + '\n'.join(md) + '\n', 'utf8')
print('wrote', sorted(p.name for p in HERE.glob('*.png')), 'and tables.md')
