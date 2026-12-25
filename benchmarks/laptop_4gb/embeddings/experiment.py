"""Experiment 5 - manual retrieval with multilingual embeddings.

Models and their required formatting:
  e5     intfloat/multilingual-e5-small: 'query: ' / 'passage: ' prefixes, mean pooling, L2 norm.
  mini   paraphrase-multilingual-MiniLM-L12-v2: no prefixes, mean pooling, L2 norm.
  qembed Qwen3-Embedding-0.6B: 'Instruct: {task}\\nQuery:{q}' on queries only, last-token pooling
         (left padding, EOS appended by the tokenizer), L2 norm.
Data: embeddings/data.py (12 questions x 2 languages, 16 candidate passages per language).
Pairs scored: query language x passage language (en-en, ar-ar, en->ar, ar->en).
Latency = encode one query (batch 1, fp16 GPU) + cosine search over 16 passages; 5 repetitions.

Usage: python embeddings/experiment.py e5|mini|qembed
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import MODELS, lat, model_meta, peak_mib, save, seed_all, timed
import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer
from embeddings.data import PASSAGES, QUESTIONS

key = sys.argv[1]
seed_all()
REPS = 5
TASK = 'Given a question from a person assembling a product, retrieve the assembly manual passage that answers it'
folder = MODELS[key][3]
t0 = time.perf_counter()
tok = AutoTokenizer.from_pretrained(folder, padding_side='left' if key == 'qembed' else 'right')
model = AutoModel.from_pretrained(folder, dtype=torch.float16).eval().cuda()
torch.cuda.synchronize()
load_s = time.perf_counter() - t0
torch.cuda.reset_peak_memory_stats()
if key == 'qembed':
    ids = tok('test')['input_ids']
    assert ids[-1] == tok.convert_tokens_to_ids('<|endoftext|>'), 'Qwen3-Embedding tokenizer must append <|endoftext|>'


def fmt(s, query):
    if key == 'e5': return ('query: ' if query else 'passage: ') + s
    if key == 'qembed' and query: return f'Instruct: {TASK}\nQuery:{s}'
    return s


@torch.inference_mode()
def encode(texts, query):
    x = tok([fmt(s, query) for s in texts], padding=True, truncation=True, max_length=512, return_tensors='pt').to('cuda')
    h = model(**x).last_hidden_state.float()
    if key == 'qembed':
        e = h[:, -1]                                   # left padding -> last position is the final token
    else:
        m = x['attention_mask'].unsqueeze(-1).float()
        e = (h * m).sum(1) / m.sum(1)
    return torch.nn.functional.normalize(e, dim=-1)


for _ in range(5): encode([QUESTIONS[0][1]], True)    # warm-up
rows = []
L = {'en': 0, 'ar': 1}
for pl in ('en', 'ar'):
    db, index_ms = timed(encode, [p[L[pl]] for p in PASSAGES], False)     # passages encoded as one batch
    for ql in ('en', 'ar'):
        def search(q):
            return (encode([q], True) @ db.T)[0].argsort(descending=True).tolist()
        ranks, times = [], []
        for rep in range(REPS):
            for target, *qs in QUESTIONS:
                order, t = timed(search, qs[L[ql]])
                times.append(t)
                if rep == 0: ranks.append(order.index(target) + 1)
        r = np.array(ranks)
        rows.append(dict(**model_meta(key), query_lang=ql, passage_lang=pl, pairing='same-language' if ql == pl else 'cross-language',
                         questions=len(QUESTIONS), candidates=len(PASSAGES), R1=float((r == 1).mean()), R5=float((r <= 5).mean()),
                         MRR=float((1 / r).mean()), ranks=' '.join(map(str, r)), **lat(times), index_16_passages_ms=index_ms,
                         precision='fp16', device='cuda', batch=1))
        print({k: rows[-1][k] for k in ('query_lang', 'passage_lang', 'R1', 'R5', 'MRR', 'median_ms')}, flush=True)
for r in rows: r.update(peak_alloc_MiB=peak_mib(), load_s=round(load_s, 2))
save(f'embeddings_{key}', rows, dict(experiment='embeddings', data='embeddings/data.py (project-authored, synthetic)',
                                     qwen_instruction=TASK if key == 'qembed' else None, reps=REPS))
