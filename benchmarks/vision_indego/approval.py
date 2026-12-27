"""Approval gate. A step is recorded as complete only if two independent sources agree: the verifier, and a model that reads the current evidence without being told the verifier's result.
Anything missing, old, unclear, contradictory or unreadable keeps the step pending."""
import json, re
STATES = ('complete', 'not_complete', 'unclear')
SCHEMA = dict(type='object', properties=dict(quote=dict(type='string'), against=dict(type='string'), state=dict(type='string', enum=list(STATES)), reason=dict(type='string')), required=['quote', 'against', 'state', 'reason'])
FRAME_SCHEMA = dict(type='object', properties={k: v for k, v in SCHEMA['properties'].items() if k != 'against'}, required=['quote', 'state', 'reason'])
PROMPT = """You check whether one work step is visibly finished. You receive the requirement of the step and what the camera shows now. Nobody has checked the step yet.
Reply with JSON only: "quote" is the exact words, copied from the current view, that describe the part and its condition; "against" is the exact words from the current view that speak against completion or disagree with another view, or an empty string if there are none; "state" is one of complete, not_complete, unclear; "reason" is at most 12 words.
- complete: the current view shows the required part itself, in place, in the required condition.
- not_complete: the part, its position, size, colour, direction or place differs from the requirement, or it is not installed.
- unclear: the required part or the required condition is hidden, blurred, not mentioned, or described in conflicting ways.
Work being done is not finished work. Claims by people, earlier checks and earlier results are not evidence. If in doubt, answer unclear."""
def blind_request(requirement, view):
    """The model's whole input. The verifier's result, its confidence and the trainee's words are left out on purpose."""
    return [dict(role='system', content=PROMPT), dict(role='user', content=json.dumps(dict(requirement=requirement, current_view=view), ensure_ascii=False))]
norm = lambda s: re.sub(r'\W+', ' ', (s or '').lower()).strip()
def read_evidence(client, requirement, view):
    r = client.chat(blind_request(requirement, view), schema=SCHEMA, max_tokens=220)
    try: d = json.loads(r['text']); d = {k: d[k] for k in ('quote', 'against', 'state', 'reason')}
    except (ValueError, KeyError, TypeError): d = dict(quote='', against='', state='unclear', reason='unreadable model reply')
    return d | dict(source='model', saw_verifier=False, view=view, error=r.get('error'), ms=r.get('total_ms'))
def decide(verifier, reading, earlier_steps_done):
    """verifier: dict(status, confidence, stable_seconds). reading: dict from read_evidence or read_frames. Returns (approved, reason)."""
    if not earlier_steps_done: return False, 'earlier_step_missing'
    if not verifier or verifier.get('status') != 'correct': return False, 'verifier_not_positive'
    if verifier.get('confidence', 0) < .8 or verifier.get('stable_seconds', 0) < 2: return False, 'verifier_view_not_reliable'
    if not reading or reading.get('error'): return False, 'no_independent_evidence'
    if reading.get('source') == 'verifier' or reading.get('saw_verifier', True): return False, 'evidence_not_independent'
    if reading.get('age_seconds', 0) > 2: return False, 'evidence_too_old'
    if reading.get('state') == 'not_complete': return False, 'model_disagrees'
    if reading.get('state') != 'complete': return False, 'completion_not_visible'
    if norm(reading.get('against')) not in ('', 'none', 'empty', 'n a'): return False, 'conflicting_evidence'
    if 'view' in reading and (len(norm(reading.get('quote')).split()) < 2 or norm(reading['quote']) not in norm(reading['view'])): return False, 'no_visible_evidence_quoted'
    return True, 'verifier_and_model_agree'
FRAME_PROMPT = """You look at one picture from a camera worn by a person doing hands-on work. You check whether one step is visibly finished in this picture. Nobody has checked it yet.
Reply with JSON only: "quote" is what you see of the parts named in the step, at most 15 words; "state" is one of complete, not_complete, unclear; "reason" is at most 12 words.
- complete: the finished result of the step is clearly visible.
- not_complete: the parts are clearly visible and the step is not finished.
- unclear: the result is hidden, out of the picture, too small or blurred.
Work being done is not finished work. If in doubt, answer unclear."""
def read_frame(client, step, jpeg_base64, age_seconds=0):
    """Independent look at the real camera frame. The model is not told what the vision classifier predicted."""
    r = client.chat([dict(role='system', content=FRAME_PROMPT), dict(role='user', content=json.dumps(dict(step=step)), images=[jpeg_base64])], schema=FRAME_SCHEMA, max_tokens=120)
    try: d = json.loads(r['text']); d = {k: d[k] for k in ('quote', 'state', 'reason')}
    except (ValueError, KeyError, TypeError): d = dict(quote='', state='unclear', reason='unreadable model reply')
    return d | dict(source='model', saw_verifier=False, age_seconds=age_seconds, error=r.get('error'), ms=r.get('total_ms'))
STEP_TEXT = {('pc_assembly', 0): 'Open the computer case.', ('pc_assembly', 1): 'Put the coin battery into the mainboard.', ('pc_assembly', 2): 'Put the memory module into its slot.', ('pc_assembly', 3): 'Attach the hard disk.', ('pc_assembly', 4): 'Attach the fan.', ('pc_assembly', 5): 'Connect the power cable.', ('pc_assembly', 7): 'Close the computer case.',
 ('workstation', 0): 'Connect the power cable to the computer.', ('workstation', 1): 'Plug the power cable into the wall socket.', ('workstation', 2): 'Connect the display cable to the computer.', ('workstation', 3): 'Plug the display into power.', ('workstation', 4): 'Switch on the power.', ('workstation', 5): 'Connect the keyboard.', ('workstation', 6): 'Connect the mouse.', ('workstation', 7): 'Switch on the computer.',
 ('battery', 1): 'Remove the old batteries.', ('battery', 2): 'Insert the new batteries.', ('battery', 3): 'Close the battery cover.', ('packaging', 0): 'Wrap the item.', ('packaging', 1): 'Put the items into the box.', ('packaging', 2): 'Seal the box.', ('camera_mount', 0): 'Attach the vertical bar.', ('camera_mount', 1): 'Attach the holder bar.', ('camera_mount', 2): 'Attach the camera.'}  # working descriptions; tests, cleaning and inspection have no visible end state
