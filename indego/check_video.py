"""CPU-only full decode. Cache successful checks by content hash."""
import json, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from fetch import RAW, BASE, REV, valid

def check(f):
    path=RAW/f['path']
    if not valid(path.read_bytes(),f): raise ValueError(path)
    out=BASE/'checks'/(f['lfs']['oid']+'.json')
    if out.exists(): return
    p=subprocess.run(['ffprobe','-v','error','-threads','1','-select_streams','v:0','-count_frames',
        '-show_entries','stream=width,height,duration,nb_frames,nb_read_frames,avg_frame_rate,start_time,codec_name',
        '-of','json',str(path)],capture_output=True,check=True)
    if p.stderr: raise ValueError((path,p.stderr[:200]))
    d=json.loads(p.stdout)['streams'][0]
    assert int(d['nb_read_frames'])==int(d['nb_frames'])>0 and float(d['duration'])>0,path
    out.write_text(json.dumps(d))
if __name__=='__main__':
    src=json.loads((BASE/'source.json').read_text())
    assert src['revision']==REV
    (BASE/'checks').mkdir(exist_ok=True)
    todo=[f for f in src['files'] if f['path'].endswith('.mp4')]
    start=time.monotonic()
    with ThreadPoolExecutor(2) as pool:
        while todo:
            ready=[f for f in todo if (RAW/f['path']).exists()]
            if not ready:
                if '--wait' in sys.argv and time.monotonic()-start<1500:
                    time.sleep(5)
                    continue
                raise SystemExit(f'{len(todo)} files missing')
            list(pool.map(check,ready))
            todo=[f for f in todo if f not in ready]
            print(len(todo),'videos remaining',flush=True)
