"""The 12 agent tools: definitions shown to every model, plus deterministic mocks without side effects."""
import json
from pydantic import BaseModel, ConfigDict, Field, ValidationError
class Strict(BaseModel): model_config = ConfigDict(extra='forbid', strict=True)
class NoArgs(Strict): pass
class Step(Strict): step_id: int = Field(description='Step number')
class Query(Strict): query: str = Field(description='What to look up', min_length=1)
class Reason(Strict): reason: str = Field(description='Why the view is not good enough', min_length=1)
class Question(Strict): question: str = Field(description='Question for the trainee', min_length=1)
class Text(Strict): text: str = Field(description='Words to speak', min_length=1)
TOOLS = dict(
 get_current_step=(NoArgs, 'Get the current step and its instruction, to answer where we are.'),
 get_procedure_history=(NoArgs, 'Get completed steps and past mistakes, to answer questions about the session.'),
 retrieve_manual=(Query, 'Search the approved manual for technical information that is not in the state.'),
 get_visual_observation=(NoArgs, 'Read the newest camera observation again.'),
 verify_action=(Step, 'Run the verification check on a step that looks correct.'),
 detect_missing_steps=(NoArgs, 'List skipped steps or absent parts.'),
 retrieve_correction=(Step, 'Get the approved correction for a step that was done wrong.'),
 request_better_view=(Reason, 'Ask the trainee to clear or improve the camera view.'),
 update_progress=(Step, 'Record a visibly correct step as complete and move to the next one.'),
 generate_assessment=(NoArgs, 'Create the final session assessment after the last step is correct.'),
 ask_for_clarification=(Question, 'Ask the trainee to explain contradictory or unclear information.'),
 speak_response=(Text, 'Speak a message when no other tool fits, for example that a supervisor must check something.'))
def schema(m):
    s = m.model_json_schema(); s.pop('title', None)
    for p in s.get('properties', {}).values(): p.pop('title', None); p.pop('minLength', None)
    s.setdefault('properties', {}); return s
NATIVE = [dict(type='function', function=dict(name=k, description=d, parameters=schema(m))) for k, (m, d) in TOOLS.items()]
TEXT = '\n'.join(f"- {k}({', '.join(f'{a}: ' + v['type'] for a, v in schema(m)['properties'].items())}): {d}" for k, (m, d) in TOOLS.items())
def args_error(name, args):
    if name not in TOOLS: return f'unknown tool {name}'
    try: TOOLS[name][0].model_validate(args); return None
    except ValidationError as e: return e.errors()[0]['msg']

def execute(name, args, state, fx, proc):
    """fx = scenario fixture. verify_action returns the fixture's ground truth, i.e. it stands in for a perfect verifier."""
    e = args_error(name, args)
    if e: return dict(error=e)
    ar = state['language'] != 'en-US'; L = 'ar' if ar else 'en'; steps = proc['steps']
    info = lambda i: dict(step_id=i, action=steps[i - 1][L], instruction=steps[i - 1]['ins_' + L], reference=f"{proc['id']}-{i:02d}")
    if 'step_id' in args and not 1 <= args['step_id'] <= len(steps): return dict(error='no such step')
    if name == 'get_current_step': return info(state['current_step']) | dict(total_steps=len(steps))
    if name == 'get_procedure_history': return dict(completed=[info(i) for i in state['completed_steps']], previous_errors=state['previous_errors'], current=info(state['current_step']), remaining_after_current=len(steps) - state['current_step'])
    if name == 'retrieve_manual': return dict(reference=fx['manual_note']['id'], text=fx['manual_note']['text']) if fx.get('manual_note') else dict(reference=None, text='The manual requires a supervisor to check conditions that a camera cannot see.' if fx['decision'] == 'escalate_to_supervisor' else state['manual_instruction'])
    if name == 'get_visual_observation': return dict(observation=state['visual_observation'], confidence=state['visual_confidence'])
    if name == 'verify_action': return dict(step_id=args['step_id'], verified=bool(fx['decision'] in ('confirm_step', 'finish_procedure') and args['step_id'] == state['current_step']))
    if name == 'detect_missing_steps':
        m = sorted({i for i in range(1, state['current_step']) if i not in state['completed_steps']} | ({fx['missing_step']} if fx.get('missing_step') else set()))
        return dict(missing=[info(i) for i in m])
    if name == 'retrieve_correction': return info(args['step_id'])
    return dict(accepted=True)
def dumps(x): return json.dumps(x, ensure_ascii=False)
