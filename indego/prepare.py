"""Build aligned, participant-disjoint tables from verified IndEgo files."""
import collections, csv, json, hashlib
from fractions import Fraction
from fetch import BASE, RAW, TASKS, REV, valid

OUT=BASE/'prepared'
SOURCE=RAW/'Mistake_Detection'
SPLIT={'u01':'train','u14':'train','u16':'train','u15':'validation','u18':'validation','u02':'test','u17':'test'}
AR={
    22:'فتح الحاسوب|تركيب البطارية|تركيب الذاكرة العشوائية|توصيل القرص الصلب|تركيب المروحة|توصيل الطاقة|التنظيف|إغلاق الحاسوب|الاختبار',
    11:'توصيل سلك الطاقة بالجهاز|توصيل سلك الطاقة بالمقبس|توصيل الشاشة|توصيل قابس الشاشة|تشغيل الطاقة|توصيل لوحة المفاتيح|توصيل الفأرة|تشغيل الحاسوب',
    16:'الاختبار الأولي|إزالة البطاريات|إدخال البطاريات|إغلاق الغطاء|اختبار البطاريات الجديدة',
    2:'تغليف المنتج|وضع المنتجات في الصندوق|إغلاق الصندوق بإحكام',
    23:'تركيب العمود الرأسي|تركيب ذراع الحامل|تركيب الكاميرا|الفحص'
}
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def table(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def save(name,rows):
    path=OUT/(name+'.csv')
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def main():
    meta=read(BASE/'source.json')
    assert meta['revision']==REV
    videos={}
    for f in meta['files']:
        p=RAW/f['path']
        if p.suffix=='.mp4':
            videos[p]=f['lfs']['oid']
        else: assert valid(p.read_bytes(),f),p
    assert len(videos)==len(set(videos.values()))==250
    clips=[];times=[];steps=[];targets=[];issues=[]
    for t,name in TASKS.items():
        folder=SOURCE/f'Task_{t}'/'annotations'
        flags=read(SOURCE/f'renamed_annotation_mistakes/A_Task_{t:02}.json')
        human={x['record_id'] for x in table(folder/'annotation_manifest.csv') if x['annotation_type']=='keystep_annotations' and x['source']=='human'}
        names=flags.pop('template')['description']
        assert len(names)==len(AR[t].split('|'))
        for j,(en,ar) in enumerate(zip(names,AR[t].split('|'))):
            steps.append(dict(task=name,step_index=j,step_en=en,step_ar=ar))
        labels=table(folder/'recording_labels.csv')
        ids={i['record_id'] for i in labels}
        for k in sorted(flags.keys()-ids):issues.append(dict(source_id=k,issue='unused_mistake_key',detail='No exact recording ID'))
        for row in labels:
            k=row['record_id']
            assert k in human
            _,user,room,_,_=k.split('_')
            video=folder.parent/'mp4_480'/f'{k}_480.mp4'
            sha=videos[video]
            info=read(BASE/'checks'/(sha+'.json'))
            length=float(info['duration'])
            fps=float(Fraction(info['avg_frame_rate']))
            uid=hashlib.sha256(sha.encode()).hexdigest()[:14]
            ref=dict(clip_id=uid,split=SPLIT[user],task=name)
            error=int(row['contains_mistake'].lower()=='true')
            assert row['contains_mistake'].lower() in ('true','false')
            clips.append(dict(**ref,participant=user,room=room,source_id=k,
                relative_path=video.relative_to(BASE).as_posix(),duration_s=length,fps=fps,
                frames=info['nb_read_frames'],width=info['width'],height=info['height'],
                has_mistake=error,has_step_targets=int(k in flags),sha256=sha))
            d=read(folder/'keystep_annotations'/f'{k}_keystep.json')
            assert k in d['file']['1']['fname']
            spans=collections.defaultdict(list)
            for v in d['metadata'].values():
                left,right=v['z']
                code=v['av']['1']
                j=int(code)
                assert names[j]==d['attribute']['1']['options'][code]
                assert 0<=left<right
                if right>length:
                    issues.append(dict(source_id=k,issue='timestamp_overrun',detail=f'{right} vs {length} s'))
                if left>=length or right>length+1/fps:continue
                right=min(right,length)
                spans[j].append((left,right))
                times.append(dict(**ref,start_s=left,end_s=right,step_index=j,action=names[j]))
            if k not in flags:
                issues.append(dict(source_id=k,issue='unmatched_step_targets',detail='Use clip flag and action times only'))
                continue
            codes,notes=flags[k]['mistakes'],flags[k]['description']
            assert int(any(codes))==error and len(names)==len(codes)==len(notes)
            for j,(code,note) in enumerate(zip(codes,notes)):
                assert code in [0,1,2]
                targets.append(dict(**ref,step_index=j,action=names[j],source_code=code,
                   flagged=int(bool(code)),annotation_note=note or '',interval_count=len(spans[j])))
    assert len(clips)==len({x['clip_id'] for x in clips})==len(videos)
    assert {x['relative_path'] for x in clips}=={v.relative_to(BASE).as_posix() for v in videos}
    times.sort(key=lambda x:(x['clip_id'],x['start_s']))
    for a,b in zip(times,times[1:]):
        if a['clip_id']==b['clip_id'] and a['end_s']-b['start_s']>0.1:
            issues.append(dict(source_id=next(c['source_id'] for c in clips if c['clip_id']==a['clip_id']),
                               issue='overlapping_actions',detail=f"{a['action']} / {b['action']}"))
    for part in set(SPLIT.values()):
        for name in TASKS.values():
            assert {x['has_mistake'] for x in clips if x['task']==name and x['split']==part}=={0,1}
    save('clips',clips);save('actions',times);save('step_targets',targets);save('vocabulary',steps);save('audit',issues)
    for part in ('train','validation','test'):
        save('splits/'+part,[x for x in clips if x['split']==part])
    for task in TASKS.values():
        # Strict transfer: test on new subject codes AND the unseen task.
        fold=[dict(clip_id=x['clip_id'],split=x['split'],task=x['task']) for x in clips
              if (x['split']=='test')==(x['task']==task)]
        assert not {x['task'] for x in fold if x['split']!='test'} & {task}
        save('unseen_task/'+task,fold)
    summary=[]
    for name in TASKS.values():
        c=[x for x in clips if x['task']==name]
        summary.append(dict(task=name,clips=len(c),mistakes=sum(x['has_mistake'] for x in c),
           **{part:sum(x['split']==part for x in c) for part in ('train','validation','test')},
           intervals=sum(x['task']==name for x in times),minutes=round(sum(x['duration_s'] for x in c)/60,2)))
    save('summary',summary)
    print(json.dumps(summary,indent=1))
    print(len(times),'intervals',len(targets),'targets',sum(int(x['frames']) for x in clips),'frames')
    print(collections.Counter(i['issue'] for i in issues))
if __name__=='__main__': main()
