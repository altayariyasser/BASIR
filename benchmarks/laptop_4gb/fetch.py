"""Fetch only whitelisted files from pinned model revisions."""
import json, urllib.request as url, shutil, sys, time
from pathlib import Path
root=Path('../../.cache')
models={
'dino':('facebook/dinov2-small','ed25f3a31f01632728cabb09d1542f84ab7b0056'),
'mobile':('timm/mobilenetv3_large_100.ra_in1k','96f46a1c52932f27492dff66c72378eb99b443a7'),
'eff':('timm/efficientnet_b0.ra_in1k','1b5383e5f79cc0f7fc067e372f8f26a5fa73f26a'),
'base':('openai/whisper-base','e37978b90ca9030d5170a5c07aadb050351a65bb'),
'small':('openai/whisper-small','973afd24965f72e36ca33b3055d56a652f456b4d'),
'qembed':('Qwen/Qwen3-Embedding-0.6B','97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3'),
'mini':('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2','e8f8c211226b894fcb81acc59f3b34ba3efd5f42'),
'e5':('intfloat/multilingual-e5-small','614241f622f53c4eeff9890bdc4f31cfecc418b3'),
'ar':('rhasspy/piper-voices','6f75de497640247e030d7607ac2a5fe335b6f8e9')}
voices={'ar':'ar/ar_JO/clartts/medium/ar_JO-clartts-medium'}
models['en']=models['ar']
models['qasr']=('Qwen/Qwen3-ASR-0.6B','5eb144179a02acc5e5ba31e748d22b0cf3e303b0')
voices['en']='en/en_US/ljspeech/medium/en_US-ljspeech-medium'
def fetch(k):
 m,r=models[k]
 files=[i['rfilename'] for i in json.load(url.urlopen(f'https://huggingface.co/api/models/{m}/revision/{r}',timeout=30))['siblings']]
 names=[f for f in files if '/' not in f and (f.endswith(('.json','.model')) or f in ['merges.txt','model.safetensors'])]
 if k in voices:names=[voices[k]+x for x in ['.onnx','.onnx.json']]
 for f in sorted(names,key=lambda x:x.endswith('safetensors')):
  dest=root/k/Path(f).name
  dest.parent.mkdir(exist_ok=True,parents=True)
  if dest.exists():continue
  print(k,f,flush=True)
  tmp=dest.with_suffix('.part')
  for i in range(3):
   try:
    with url.urlopen(f'https://huggingface.co/{m}/resolve/{r}/{f}?download=true&attempt={i}',timeout=90) as src,tmp.open('wb') as out:
     shutil.copyfileobj(src,out,1024**2)
     if src.length:raise IOError('short download')
    tmp.replace(dest)
    break
   except Exception as e:
    print(e,flush=True)
    if i==2:raise
    time.sleep(2)
if __name__=='__main__':
 for k in sys.argv[1:]:
  try:fetch(k)
  except Exception as e:print('failed',k,e,flush=True)


