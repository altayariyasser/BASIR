"""BASIR held-out fixture probe and bilingual manual search."""
import json, sys, time, torch, transformers
import numpy as np
from desktop_4070 import samples, root, states
from transformers import AutoImageProcessor, AutoTokenizer, AutoModel
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import f1_score

revisions = {
    'facebook/dinov2-base':'f9e44c814b77203eaa57a6bdbbd535f21ede1415',
    'google/siglip-base-patch16-224':'7fd15f0689c79d79e38b1c2e2e2370a7bf2761ed',
    'intfloat/multilingual-e5-large':'3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3',
    'BAAI/bge-m3':'5617a9f61b028005a4858fdac845db406aefb181',
}
# Fictional approved steps in English, with independently worded Arabic and English questions.
manual = [
("Place the chassis inside the outline before fitting parts.","Where does the frame go initially?","وين أحط الهيكل في البداية؟"),
("The front wheel must show its blue mark on the outside.","Which color should face me at the front?","وش لون العلامة اللي لازم أشوفها بالعجلة الأمامية؟"),
("The rear wheel must show its yellow side on the outside.","Which way round does the back tire go?","الكفر الخلفي أركبه على أي وجه؟"),
("If yellow shows on the front wheel, reverse it and check the blue mark.","I see yellow in front. How can I fix it?","الأصفر طالع قدام كيف أصحح الخطأ؟"),
("If blue shows on the rear wheel, turn it over to expose yellow.","The back tire is showing blue. How do I correct it?","اللون الأزرق ظاهر ورا وش أسوي؟"),
("When hands hide the part, move them away and hold still for a new check.","My fingers cover the wheel, what now?","يدي مغطيه القطعة كيف أخليك تشوف؟"),
("When glare obscures the view, reposition the light source.","The image has a bright reflection. What should I change?","فيه لمعة قوية على الصورة كيف أخففها؟"),
("If the work area is cropped, move the camera farther away.","Only half the frame is in shot.","نصف السيارة خارج التصوير وش الحل؟"),
("Install the front pair before starting the rear axle.","Can I start at the back first?","أقدر أبدأ بالعجلات الخلفية؟"),
("Pause the session to take a break without losing progress.","How do I take a short rest and continue later?","أبغى أرتاح شوي بدون ما يضيع شغلي"),
("Press replay to hear the current spoken instruction again.","I missed the last voice message.","ما سمعت آخر توجيه كيف أعيده؟"),
("Select the language menu to change the spoken prompts.","Can the coach talk to me in Arabic?","كيف أغير لغة المساعد للإنجليزية؟"),
("Leave fastener tightness for supervisor inspection.","Who checks if the bolts are secure?","من يتأكد أن المسامير مشدودة؟"),
("A missing wheel must be fitted before proceeding.","One tire is absent. Can I move ahead?","ناقصني كفر واحد أقدر أكمل؟"),
("The session report shows errors, recoveries and timestamps.","Where can I review the mistakes I fixed?","وين ألقى الأخطاء اللي عدلتها؟"),
("If the system rejects a clear view repeatedly, ask a supervisor for review.","I tried three times with a clear image and still failed.","الصورة واضحة بس يرفض كل مرة لمين أرجع؟"),
]
def timed(fn):
    torch.cuda.synchronize()
    start=time.perf_counter()
    result=fn()
    torch.cuda.synchronize()
    return result,round((time.perf_counter()-start)*1000,3)

@torch.inference_mode()
def run(m):
    assert torch.cuda.is_available()
    torch.manual_seed(42)
    torch.cuda.reset_peak_memory_stats()
    rev=revisions[m]
    vision=m.startswith(('facebook/','google/'))
    model=AutoModel.from_pretrained(m,revision=rev,dtype=torch.float16).eval().cuda()
    spec=dict(model=m,revision=rev,gpu=torch.cuda.get_device_name(),
              torch=torch.__version__,transformers=transformers.__version__,dtype='float16')
    if vision:
        proc=AutoImageProcessor.from_pretrained(m,revision=rev,use_fast=False)
        encoder=getattr(model,'vision_model',model)
        def embed(im):
            x=proc(images=im,return_tensors='pt').pixel_values.to('cuda',torch.float16)
            out=encoder(pixel_values=x)
            v=out.last_hidden_state[:,0] if m.startswith('facebook/') else out.pooler_output
            return v.float().cpu().numpy()[0]
        train=list(samples(0,60,False))
        test=list(samples(300,30,True))
        data=train+test
        for _ in range(5):embed(train[0][1])
        vectors,ms=zip(*(timed(lambda:embed(im)) for k,im,y in data))
        X=np.stack(vectors)
        y=np.array([s for k,im,s in data])
        n=len(train)
        rows=[]
        for head,clf in [('linear',LogisticRegression(C=0.1,max_iter=1000)),
                         ('mlp',MLPClassifier(hidden_layer_sizes=(64,),max_iter=400,random_state=42))]:
            pipe=make_pipeline(StandardScaler(),clf).fit(X[:n],y[:n])
            preds=pipe.predict(X[n:])
            print(m,head,f1_score(y[n:],preds,average='macro'),flush=True)
            rows.extend(dict(key=k,y=s,p=p,ms=t,head=head) for (k,im,s),p,t in zip(test,preds,ms[n:]))
    else:
        tok=AutoTokenizer.from_pretrained(m,revision=rev)
        e5=m.startswith('intfloat')
        def embed(s,query=True):
            if e5:s=('query: ' if query else 'passage: ')+s
            batch=tok(s,return_tensors='pt',truncation=True,max_length=512).to('cuda')
            h=model(**batch).last_hidden_state.float()
            v=h.mean(1) if e5 else h[:,0]
            return torch.nn.functional.normalize(v).cpu().numpy()[0]
        docs=np.stack([embed(d,False) for d,en,ar in manual])
        rows=[]
        for i,(_,en,ar) in enumerate(manual):
            for lang,q in [('ar',ar),('en',en)]:
                def search():return np.argsort(-(docs@embed(q))).tolist()
                results=[timed(search) for _ in range(3)]
                order=results[0][0]
                rows.append(dict(key=i,language=lang,rank=order.index(i)+1,top=order[:5],ms=[t for o,t in results]))
        print(m,'Recall@1',np.mean([r['rank']==1 for r in rows]))
    spec['peak_allocated_mib']=round(torch.cuda.max_memory_allocated()/2**20)
    return dict(spec=spec,rows=rows)

if __name__=='__main__':
    m=sys.argv[1]
    (root/(m.split('/')[-1]+'.json')).write_text(json.dumps(run(m),indent=2))
