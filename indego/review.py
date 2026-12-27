"""Build a local review page from training data only. No external services."""
import json
from prepare import BASE, OUT, table

clips={x['clip_id']:dict(x,actions=[],errors=[]) for x in table(OUT/'splits/train.csv')}
for x in table(OUT/'actions.csv'):
    if x['clip_id'] in clips:
        clips[x['clip_id']]['actions'].append([float(x['start_s']),float(x['end_s']),x['action']])
for x in table(OUT/'step_targets.csv'):
    if x['clip_id'] in clips and x['flagged']=='1':
        clips[x['clip_id']]['errors'].append(x['action']+' — '+x['annotation_note'])
data=json.dumps(list(clips.values()),ensure_ascii=False).replace('<','\\u003c')
html="""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>BASIR | Training clips</title>
<style>
body{background:#f6f6f0;color:#122f32;margin:4% auto;padding:0 4%;max-width:1060px;font:16px/1.5 system-ui}
header,section{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}header{font-weight:650;border-bottom:1px solid #c2d2c6;padding-bottom:14px}
h1{letter-spacing:-.04em;margin:20px 0 10px}select,button{font:inherit;cursor:pointer;border:1px solid #c4d1ce;border-radius:8px;padding:10px;background:white;color:inherit}
select{max-width:100%}main{display:grid;grid-template-columns:1fr 1fr;gap:22px;margin:18px 0}video{width:100%;background:#122f32;aspect-ratio:1;border-radius:12px}
aside{background:white;padding:16px;border-radius:12px}h2{font-size:19px;margin:0 0 10px}aside button{text-align:left;margin-bottom:4px;display:block;width:100%}
button.active{background:#12685c;color:white}p{margin:8px 0 14px}#issues{background:#f9ebce;padding:10px 14px;border-radius:7px}
a{color:#18594d}small{color:#476364}@media(max-width:720px){main{grid-template-columns:1fr}}
</style>
<header><span>BASIR &nbsp; / &nbsp; بصير</span><span>IndEgo · Training only</span></header>
<h1>Review the procedure</h1>
<p>Choose a clip and click an action to replay it. Mistake notes refer to the whole attempt at a step.</p>
<section><select aria-label="Task" id="task"></select><select aria-label="Outcome" id="filter"><option value="">All outcomes</option><option value="1">With mistakes</option><option value="0">No recorded mistakes</option></select><select aria-label="Recording" id="clip"></select></section>
<main><div><video muted controls playsinline preload="metadata" id="video"></video><p id="issues"></p><a id="file">Open original MP4</a></div>
<aside><h2>Human action labels</h2><div id="actions"></div><small>Unlabeled time is left blank. Seeing an action does not establish that it was completed correctly.</small></aside></main>
<footer>Source · <a href="https://huggingface.co/datasets/FraunhoferIPK/IndEgo">IndEgo, Chavan et al.</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · Adapted annotation display</footer>
<script>
const data=DATA_HERE,$=id=>document.getElementById(id),v=$('video'),c=$('clip'),t=$('task'),f=$('filter');
for(const x of new Set(data.map(d=>d.task)))t.add(new Option(x.replaceAll('_',' '),x));
function refresh(){c.replaceChildren();for(const d of data.filter(d=>d.task===t.value&&(!f.value||f.value===d.has_mistake)))c.add(new Option(d.source_id,d.clip_id));openClip()}
function openClip(){
 const d=data.find(d=>d.clip_id===c.value);v.src=d.relative_path;$('file').href=d.relative_path;
 $('issues').textContent=d.has_step_targets==='0'?'Detailed mistake labels unavailable.':d.errors.join(' • ')||'No recorded mistake.';
 const a=$('actions');a.replaceChildren();
 for(const [start,end,label] of d.actions){
 const btn=document.createElement('button');btn.textContent=start.toFixed(1)+'–'+end.toFixed(1)+' s  ·  '+label;
 btn.onclick=()=>{v.currentTime=start;v.play().catch(()=>{})};a.append(btn)}
 v.ontimeupdate=()=>d.actions.forEach(([s,e],i)=>a.children[i].classList.toggle('active',s<=v.currentTime&&v.currentTime<e))
}
t.onchange=f.onchange=refresh;c.onchange=openClip;refresh();
</script></html>"""
(BASE/'review.html').write_text(html.replace('DATA_HERE',data),encoding='utf8')
