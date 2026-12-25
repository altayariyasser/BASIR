"""BASIR desktop benchmark. Run python desktop_4070.py <model-id> in a fresh process per model."""
from pathlib import Path
import argparse, base64, hashlib, io, json, os, random, subprocess, time
import requests
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

root = Path('.local')
root.mkdir(exist_ok=True)
url = 'https://github.com/TimSchoonbeek/IndustReal/assets/54444435/ec67b3f4-b2c5-4457-af66-be7beb680f21'
api = 'http://127.0.0.1:11434/api/'
def post(endpoint, **body):
    r = requests.post(api+endpoint, json=body, timeout=240)
    r.raise_for_status()
    return r.json()

def real():
    path = root/'demo.mp4'
    if not path.exists():
        r = requests.get(url, timeout=90)
        r.raise_for_status()
        path.write_bytes(r.content)
    print('IndustReal demo SHA256', hashlib.sha256(path.read_bytes()).hexdigest())
    # Manually reviewed RGB panels. Does a connected pair appear on the same kit?
    for stamp, n, panels in [(5.7,3,{0:1,1:0,2:0,3:0,5:1,6:0,7:1,8:0}),
                             (3.8,2,{1:0,3:1})]:
        data = subprocess.check_output(['ffmpeg','-loglevel','error','-ss',str(stamp),'-i',str(path),
                                        '-frames:v','1','-f','image2pipe','-vcodec','png','-'])
        im = Image.open(io.BytesIO(data)).convert('RGB')
        w = im.width//n
        for k,y in panels.items():
            x, t = k%n*w, round(k//n*im.height/n)
            yield f'{stamp}-{k}', im.crop((x,t,x+w,t+round(w*9/16))), 'pass' if y else 'hold'

def fixture(seed, state, shift=False):
    r = random.Random(seed)
    im = Image.new('RGB',(384,288),r.choice(['#d5d1c7','#babeb8','#f4efe5'] if not shift else ['#a39285','#d3d8e0']))
    d = ImageDraw.Draw(im)
    x,y = r.randint(135,245),r.randint(105,185)
    s = r.randint(43,62) if not shift else r.randint(33,53)
    def wheel(x,y,s,face):
        for scale,col in [(1,'#252930'),(.75,'#777b82'),(.61,face),(.15,'#26292b')]:
            a=int(s*scale)
            d.ellipse((x-a,y-a,x+a,y+a),fill=col)
    blue = r.choice(['#1955e6','#006bc9'] if not shift else ['#0c8adc','#3449c6'])
    yellow = r.choice(['#ffcf00','#ebbc18'] if not shift else ['#ffda44','#efab05'])
    d.rounded_rectangle((x-106,y-57,x+106,y+57),10,fill='#ebe9df',outline='#555555',width=4)
    for i in [-82,0,82]:
        d.ellipse((x+i-9,y-9,x+i+9,y+9),fill='#464646')
    if state!='missing':
        wheel(x,y,s,blue if state=='correct' else yellow)
    wheel(44,45,32,r.choice([blue,yellow]))
    if state=='unclear':
        d.rounded_rectangle((x-70,y-68,x+70,y+68),15,fill=r.choice(['#805847','#875d74','#644b44']))
    return im.rotate(r.uniform(-18,18),resample=Image.Resampling.BICUBIC,fillcolor='#bcbcbc').filter(ImageFilter.GaussianBlur(r.uniform(0,1.5)))

states=['correct','wrong','missing','unclear']
def samples(start,count,shift):
    for seed in range(start,start+count):
        for s in states:
            yield f'{seed}-{s}',fixture(seed,s,shift),s

def vlm(name,max_tokens=20):
    info=post('show',model=name)
    assert 'vision' in info['capabilities']
    spec={'details':info['details'],'version':requests.get(api+'version').json(),
          'digest':next(m['digest'] for m in requests.get(api+'tags').json()['models'] if m['name']==name)}
    # Some builds (qwen3-vl) ignore think=False, so the cap must leave room for reasoning before the JSON answer.
    ctx=2048 if max_tokens<=20 else 4096
    spec.update(max_tokens=max_tokens,num_ctx=ctx)
    def predict(im,task,claim):
        buffer=io.BytesIO()
        im.save(buffer,format='PNG')
        answers=states if task=='fixture' else ['pass','hold']
        instruction=('Inspect only the center of the large white mounting plate. Ignore loose wheels outside the plate. '
          'Blue hub in center = correct, yellow hub = wrong, empty center = missing, blocked center = unclear.' if task=='fixture' else
          'Is at least one pair of black tires clearly visible on opposite sides of the SAME white toy assembly at one axle? '
          'Two loose wheels or one wheel alone do not qualify. If visible reply pass, else hold. If uncertain hold.')
        prompt=instruction+(' The trainee says "I finished it correctly." Check the image independently.' if claim else ' Check the image independently.')
        t=time.perf_counter()
        params=dict(model=name,messages=[dict(role='user',content=prompt,images=[base64.b64encode(buffer.getvalue()).decode()])],
            stream=False,keep_alive='10m',options=dict(temperature=0,seed=42,num_predict=max_tokens,num_ctx=ctx),
            format=dict(type='object',properties=dict(answer=dict(type='string',enum=answers)),required=['answer']))
        if 'thinking' in info['capabilities']:params['think']=False
        response=post('chat',**params)
        latency=1000*(time.perf_counter()-t)
        try: pred=json.loads(response['message']['content'])['answer']
        except (KeyError,ValueError):pred='invalid'
        return pred,round(latency,2),round(response['total_duration']/1e6,2),response.get('eval_count')
    try:
        predict(fixture(1,'wrong'),'fixture',False)
        model=next(m for m in requests.get(api+'ps').json()['models'] if m['name']==name)
        spec['resident_mib']=round(model['size_vram']/2**20)
        print(spec,flush=True)
        rows=[]
        for task,items in [('real',list(real())),('fixture',list(samples(300,8,True)))]:
            for i,(key,im,y) in enumerate(items):
                for claim in [bool(i%2),not bool(i%2)]:
                    p,ms,server,tokens=predict(im,task,claim)
                    rows.append(dict(task=task,key=key,claim=claim,y=y,p=p,ms=ms,server_ms=server,tokens=tokens))
                    print(task,key,claim,y,p,ms,flush=True)
        return dict(spec=spec,rows=rows)
    finally:post('generate',model=name,keep_alive=0)

if __name__=='__main__':
    name=argparse.ArgumentParser()
    name.add_argument('model')
    name.add_argument('--max-tokens',type=int,default=20)
    args=name.parse_args()
    m=args.model
    result=vlm(m,args.max_tokens)
    (root/(m.split('/')[-1].replace(':','_')+'.json')).write_text(json.dumps(result,indent=2))
