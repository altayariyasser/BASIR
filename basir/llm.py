"""Optional local models through Ollama. They explain and they can object. They never approve."""
import base64, json, urllib.request
from . import config

STATES = ('complete', 'not_complete', 'unclear')


def _chat(model, messages, schema=None, timeout=8, n=120):
    body = dict(model=model, messages=messages, stream=False, think=False, keep_alive='10m', options=dict(temperature=0, num_predict=n, num_ctx=2048))
    if schema: body['format'] = schema
    r = urllib.request.Request(config.OLLAMA + '/api/chat', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    with urllib.request.urlopen(r, timeout=timeout) as f: return json.load(f)['message']['content']


def explain(question, step, seen, lang):
    """Answers a free question from the approved step text only. Returns None if the model is off, late or broken."""
    if not config.LLM: return None
    facts = dict(step=step['title'][lang], instruction=step['say']['instruct'][lang], reason=step['say']['why'][lang], camera_sees=seen)
    sys = (f"You help a trainee during one work step. Answer in {'simple Arabic' if lang == 'ar' else 'simple English'}, one or two short sentences, using only the facts given. "
           'If the facts do not answer the question, say that the supervisor can help. Never say that the step is finished, correct or approved: only the camera check decides that.')
    try: return _chat(config.LLM, [dict(role='system', content=sys), dict(role='user', content=json.dumps(dict(facts=facts, question=question[:300]), ensure_ascii=False))], timeout=config.LLM_TIMEOUT).strip()[:400] or None
    except Exception: return None


SCHEMA = dict(type='object', properties=dict(seen=dict(type='string'), state=dict(type='string', enum=list(STATES))), required=['seen', 'state'])


def second_opinion(jpeg, target, expect):
    """Independent look at the picture. The model is not told what the verifier found. Returns a verdict string."""
    sys = ('You look at one picture of a printed work mat from above. An arrow on the mat points to the front. Reply with JSON: "seen" is what lies inside the named ring, at most 12 words; '
           '"state" is complete if a disc lies fully inside that ring and shows the required colour, not_complete if the ring is empty or the disc shows another colour or is off centre, unclear if a hand, blur or glare hides it. If in doubt, answer unclear.')
    try: s = json.loads(_chat(config.REVIEWER, [dict(role='system', content=sys), dict(role='user', content=f'Ring: {target.upper()}. Required colour: {expect}.', images=[base64.b64encode(jpeg).decode()])], SCHEMA, timeout=7))['state']
    except TimeoutError: return 'timeout'
    except Exception: return 'error'
    return s if s in STATES else 'error'
