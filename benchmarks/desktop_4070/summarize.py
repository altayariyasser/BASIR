"""Copy finished measurements from .local into results/ and rebuild README.md. Run from the repository root."""
import json, statistics as st, shutil
from pathlib import Path
here=Path(__file__).parent
res=here/'results'
res.mkdir(exist_ok=True)
load=lambda f: json.loads((res/f).read_text(encoding='utf8')) if (res/f).exists() else None
def p95(v): v=sorted(v); return v[min(len(v)-1,int(.95*len(v)))]
names=dict(vlm=[('Gemma 4 12B','gemma4_12b'),('Qwen3.5 9B','qwen3.5_9b'),('Qwen3-VL 8B','qwen3-vl_8b'),('Qwen3-VL 4B','qwen3-vl_4b')],
    vision=[('DINOv2 Base','dinov2-base'),('SigLIP Base','siglip-base-patch16-224')],
    search=[('Multilingual E5 Large','multilingual-e5-large'),('BGE-M3','bge-m3')],
    voice=[('Chatterbox Multilingual','chatterbox')],
    asr=[('Qwen3-ASR 1.7B','Qwen3-ASR-1.7B'),('Whisper Large v3 Turbo','whisper-large-v3-turbo')])
for group in names.values():
    for _,f in group:
        src=Path('.local')/(f+'.json')
        if src.exists(): shutil.copyfile(src,res/(f+'.json'))
out=[]
def table(title,note,head,rows):
    out.extend(['','## '+title,'',note,'','| '+' | '.join(head)+' |','|'+'---|'*len(head)]+['| '+' | '.join(map(str,r))+' |' for r in rows])
pending=lambda n,k:[n]+['pending']*k
rows=[]
for n,f in names['vlm']:
    d=load(f+'.json')
    if not d: rows.append(pending(n,7)); continue
    c=[n]
    for task,good in (('real','pass'),('fixture','correct')):
        r=[x for x in d['rows'] if x['task']==task]; neg=[x for x in r if x['y']!=good]
        c+=[f"{sum(x['y']==x['p'] for x in r)}/{len(r)}",f"{sum(x['p']==good for x in neg)}/{len(neg)}"]
    ms=[x['ms'] for x in d['rows']]
    rows.append(c+[f"{sum(x['p']=='invalid' for x in d['rows'])}/{len(d['rows'])}",f'{st.median(ms):.0f} / {p95(ms):.0f}',d['spec'].get('max_tokens',20)])
table('Visual reasoning','Real = 10 hand-labelled crops from the IndustReal demo video, each asked with and without the trainee claiming success. Synthetic = 32 generated wheel images, asked the same two ways. A false approval passes work that should be held.',
 ['Model','Real correct','Real false approvals','Synthetic correct','Synthetic false approvals','No valid answer','Median / p95 ms','Token limit'],rows)
rows=[]
for n,f in names['vision']:
    d=load(f+'.json')
    if not d: rows.append(pending(n,6)); continue
    from sklearn.metrics import f1_score
    for h in ('linear','mlp'):
        r=[x for x in d['rows'] if x['head']==h]; neg=[x for x in r if x['y']!='correct']; ms=[x['ms'] for x in r]
        rows.append([n,h,f"{f1_score([x['y'] for x in r],[x['p'] for x in r],average='macro'):.3f}",f"{sum(x['y']==x['p'] for x in r)}/{len(r)}",f"{sum(x['p']=='correct' for x in neg)}/{len(neg)}",f'{st.median(ms):.1f} / {p95(ms):.1f}',d['spec']['peak_allocated_mib']])
table('Visual features','Synthetic images only: 240 training and 120 shifted test images over four states. Time covers preprocessing and the encoder, not the classifier head.',
 ['Encoder','Classifier','Macro F1','Correct','False approvals','Median / p95 ms','Peak MiB'],rows)
rows=[]
for n,f in names['search']:
    d=load(f+'.json')
    if not d: rows.append(pending(n,6)); continue
    for l in ('ar','en'):
        r=[x for x in d['rows'] if x['language']==l]; ms=[t for x in r for t in x['ms']]
        rows.append([n,dict(ar='Arabic',en='English')[l],f"{sum(x['rank']==1 for x in r)}/{len(r)}",f"{sum(x['rank']<=5 for x in r)}/{len(r)}",f"{st.mean(1/x['rank'] for x in r):.3f}",f'{st.median(ms):.1f} / {p95(ms):.1f}',d['spec']['peak_allocated_mib']])
table('Manual search','16 fictional English manual passages, each with one Arabic and one English question.',
 ['Model','Questions','Recall@1','Recall@5','MRR','Median / p95 ms','Peak MiB'],rows)
rows=[]
for n,f in names['voice']:
    d=load(f+'.json')
    if not d: rows.append(pending(n,4)); continue
    for l in ('ar','en'):
        r=[x for x in d['rows'] if x['lang']==l]
        rows.append([n,dict(ar='Arabic',en='English')[l],f"{st.median(x['ms'] for x in r)/1000:.2f}",f"{sum(x['ms'] for x in r)/1000/sum(x['seconds'] for x in r):.2f}",d['spec']['peak_allocated_mib']])
table('Voice output','Eight short coaching prompts per language. Real-time factor is processing time divided by audio length; below 1 is faster than speech. Pronunciation still needs human listeners.',
 ['Model','Language','Median seconds per prompt','Real-time factor','Peak MiB'],rows)
rows=[]
for n,f in names['asr']:
    d=load(f+'.json')
    if not d: rows.append(pending(n,6)); continue
    for l in ('ar','en'):
        c=[n,dict(ar='Arabic',en='English')[l]]
        for task in ('fleurs','synthetic'):
            r=[x for x in d['rows'] if x['lang']==l and x['task']==task]
            c.append(f"{100*sum(x['errors'] for x in r)/sum(x['words'] for x in r):.1f}% (n={len(r)})" if r else 'n/a')
        r=[x for x in d['rows'] if x['lang']==l]
        rows.append(c+[f"{st.median(x['ms'] for x in r):.0f}",f"{sum(x['ms'] for x in r)/1000/sum(x['seconds'] for x in r):.3f}",d['spec']['peak_allocated_mib']])
table('Speech input','Word error rate, lower is better. Read speech = real recordings from FLEURS test (Egyptian Arabic and US English). Commands = Chatterbox-generated audio, not human speech. No Saudi dialect recordings were tested.',
 ['Model','Language','Read speech error','Synthetic command error','Median ms','Real-time factor','Peak MiB'],rows)
head=(here/'header.md').read_text(encoding='utf8').rstrip()
(here/'README.md').write_text(head+'\n'+'\n'.join(out)+'\n',encoding='utf8')
