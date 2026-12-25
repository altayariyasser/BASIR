"""Voice generation, then real read speech and synthetic command recognition."""
import tarfile, io, sys, re, time, unicodedata, json, random
from pathlib import Path
import numpy as np
import torch, soundfile as sf
from huggingface_hub import hf_hub_download,snapshot_download
from importlib.metadata import version

revisions={
    'ResembleAI/chatterbox':'5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18',
    'Qwen/Qwen3-ASR-1.7B':'7278e1e70fe206f11671096ffdd38061171dd6e5',
    'openai/whisper-large-v3-turbo':'41f01f3fe87f28c78e2fbf8b568835947dd65ed9',
}
root=Path('.local')
root.mkdir(exist_ok=True)
prompts={
'en':['Check the front wheel again.','I am finished. What is next?','Repeat the last instruction.','Is this the right direction?',
      'Turn the wheel so the blue mark faces out.','Move your hand away from the camera.','The rear wheel is missing.','Correct. Now fit the next wheel.'],
'ar':['تأكد من العجلة الأمامية مرة ثانية.','خلصت وش الخطوة اللي بعدها؟','أعد التعليمات الأخيرة.','هل هذا الاتجاه صحيح؟',
      'اقلب العجلة حتى تظهر العلامة الزرقاء.','أبعد يدك عن الكاميرا.','العجلة الخلفية غير موجودة.','صحيح. الآن ركب العجلة التالية.']}
def timed(fn):
    torch.cuda.synchronize()
    start=time.perf_counter()
    output=fn()
    torch.cuda.synchronize()
    return output, round((time.perf_counter()-start)*1000,2)
def normalize(s):
    s=unicodedata.normalize('NFKC',s.lower()).translate(str.maketrans('أإآى','اااي'))
    return ' '.join(re.sub(r'[^\w\s]',' ',re.sub('[ـً-ْٰ]','',s)).split())

def generate():
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    path=Path(snapshot_download('ResembleAI/chatterbox',revision=revisions['ResembleAI/chatterbox'],local_files_only=True))
    net=ChatterboxMultilingualTTS.from_local(path,'cuda')
    spec.update(revision=path.name,chatterbox=version('chatterbox-tts'),sample_rate=net.sr)
    net.generate('Start the check.',language_id='en')
    for i in range(8):
        for lang in prompts:
            s=prompts[lang][i]
            audio,ms=timed(lambda:net.generate(s,language_id=lang).detach().cpu().flatten().numpy())
            assert np.isfinite(audio).all() and np.max(abs(audio))>0
            sf.write(root/f'{lang}{i}.wav',audio,net.sr)
            yield dict(key=i,lang=lang,ms=ms,seconds=len(audio)/net.sr)
def read_test(lang):
    rev='70bb2e84b976b7e960aa89f1c648e09c59f894dd'
    folder='ar_eg' if lang=='ar' else 'en_us'
    def get(fname):
        return hf_hub_download('google/fleurs','data/'+folder+'/'+fname,repo_type='dataset',revision=rev)
    lines=Path(get('test.tsv')).read_text(encoding='utf8').splitlines()
    lookup={}
    ids=set()
    for line in lines:
        row=line.split('\t')
        if row[0] in ids:continue
        lookup[row[1]]=row[3]
        ids.add(row[0])
        if len(lookup)==21:break
    sounds={}
    with tarfile.open(get('audio/test.tar.gz'),'r:gz') as tar:
        for item in tar:
            key=Path(item.name).name
            if key in lookup:
                audio,sr=sf.read(io.BytesIO(tar.extractfile(item).read()),dtype='float32')
                assert sr==16000
                sounds[key]=audio
    return [(k,t,sounds[k]) for k,t in lookup.items()]
def recognize(m):
    from jiwer import process_words
    import librosa
    path=Path(snapshot_download(m,revision=revisions[m],local_files_only=True))
    spec.update(revision=path.name,transformers=version('transformers'))
    if 'whisper' in m:
        from transformers import AutoProcessor, WhisperForConditionalGeneration
        net=WhisperForConditionalGeneration.from_pretrained(path,dtype=torch.float16).eval().cuda()
        processor=AutoProcessor.from_pretrained(path)
        def predict(a,l):
            b=processor(a,sampling_rate=16000,return_tensors='pt',return_attention_mask=True)
            tokens=net.generate(input_features=b.input_features.to('cuda',torch.float16),
                attention_mask=b.attention_mask.cuda(),language=l,task='transcribe',max_new_tokens=128,do_sample=False)
            return processor.batch_decode(tokens,skip_special_tokens=True)[0]
    else:
        from qwen_asr import Qwen3ASRModel
        spec['qwen_asr']=version('qwen-asr')
        net=Qwen3ASRModel.from_pretrained(str(path),dtype=torch.float16,device_map='cuda:0',max_inference_batch_size=1,max_new_tokens=128)
        def predict(a,l):
            return net.transcribe(audio=(a,16000),language={'en':'English','ar':'Arabic'}[l])[0].text
    for lang in prompts:
        real=read_test(lang)
        predict(real[0][2],lang)
        items=[('fleurs',k,t,a) for k,t,a in real[1:]]
        for i,s in enumerate(prompts[lang]):
            f=root/f'{lang}{i}.wav'
            if f.exists():
                a,_=librosa.load(f,sr=16000)
                items.append(('synthetic',i,s,a))
        for kind,key,ref,a in items:
            p,ms=timed(lambda:predict(a,lang))
            e=process_words(normalize(ref),normalize(p))
            yield dict(task=kind,key=key,lang=lang,words=e.hits+e.substitutions+e.deletions,
                       errors=e.substitutions+e.deletions+e.insertions,ms=ms,seconds=len(a)/16000)

if __name__=='__main__':
    torch.manual_seed(42)
    random.seed(42)
    np.random.seed(42)
    torch.cuda.reset_peak_memory_stats()
    m=sys.argv[1]
    spec=dict(model=m,gpu=torch.cuda.get_device_name(),torch=torch.__version__)
    rows=[]
    with torch.inference_mode():
        for row in (generate() if m=='ResembleAI/chatterbox' else recognize(m)):
            print(row,flush=True)
            rows.append(row)
    spec['peak_allocated_mib']=round(torch.cuda.max_memory_allocated()/2**20)
    (root/(m.split('/')[-1]+'.json')).write_text(json.dumps(dict(spec=spec,rows=rows),indent=2))
