"""Download pinned IndEgo 480p clips and annotation files, resumably."""
from pathlib import Path
import concurrent.futures as cf
import hashlib, json, threading, time, requests

BASE = Path(__file__).resolve().parents[1] / 'data' / 'indego'
REV = 'c822468b5e0c9c42ebbf2939d3be936c2b203704'
REPO = 'FraunhoferIPK/IndEgo'
TASKS = {22:'pc_assembly',11:'workstation',16:'battery',2:'packaging',23:'camera_mount'}
RAW = BASE/'raw'
local = threading.local()

def request(url):
    if not hasattr(local,'session'):
        local.session=requests.Session()
    for i in range(5):
        try:
            r=local.session.get(url,timeout=(15,100))
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            if i==4: raise RuntimeError(f"{type(e).__name__}: {url}") from None
            time.sleep(min(45, 2**i*2))

def tree(folder):
    url=f'https://huggingface.co/api/datasets/{REPO}/tree/{REV}/Mistake_Detection/{folder}'
    data=[]
    while url:
        r=request(url)
        data.extend(r.json())
        url=r.links.get('next',{}).get('url')
    return [f for f in data if f['type']=='file']

def valid(b,f):
    if len(b)!=f['size']: return False
    if 'lfs' in f: return hashlib.sha256(b).hexdigest()==f['lfs']['oid']
    return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==f['oid']

def fetch(f):
    p=RAW/f['path']
    if not p.resolve().is_relative_to(RAW.resolve()): raise ValueError(p)
    if p.is_file() and valid(p.read_bytes(),f): return
    p.parent.mkdir(parents=True,exist_ok=True)
    b=request(f"https://huggingface.co/datasets/{REPO}/resolve/{REV}/{f['path']}").content
    if not valid(b,f): raise ValueError('checksum mismatch '+f['path'])
    tmp=p.with_suffix(p.suffix+'.part')
    tmp.write_bytes(b)
    tmp.replace(p)

def main():
    BASE.mkdir(exist_ok=True,parents=True)
    manifest=BASE/'source.json'
    with cf.ThreadPoolExecutor(8) as pool:
        if manifest.exists():
            src=json.loads(manifest.read_text())
            assert src['revision']==REV
            files=src['files']
        else:
            folders=['renamed_annotation_mistakes']+[f'Task_{t}/{sub}' for t in TASKS for sub in ('annotations','annotations/keystep_annotations','mp4_480')]
            files=[f for group in pool.map(tree,folders) for f in group if f['path'].endswith(('.csv','.json','.mp4')) and ('renamed_annotation' not in f['path'] or f['path'].endswith(tuple(f'A_Task_{t:02}.json' for t in TASKS)))]
            for t in TASKS:
                print(t,sum(f'/Task_{t}/' in x['path'] and x['path'].endswith('mp4') for x in files))
            manifest.write_text(json.dumps(dict(repo=REPO,revision=REV,files=files),indent=1))
        print(len(files),'files',sum(f['size'] for f in files),'bytes',flush=True)
        def priority(f):
            p=f['path']
            return 0 if p.endswith('.csv') or 'renamed_annotation' in p else 1 if p.endswith('json') else 2
        jobs={pool.submit(fetch,f):f for f in sorted(files,key=priority)}
        bad=[]
        for i,j in enumerate(cf.as_completed(jobs),1):
            if j.exception():
                bad.append(jobs[j]['path'])
                print('ERROR',j.exception(),flush=True)
            if i%25==0: print(i,'/',len(files),flush=True)
        if bad: raise SystemExit(f'{len(bad)} files failed. Run again to retry.')
        print('Verified all files.',flush=True)
if __name__=='__main__': main()
