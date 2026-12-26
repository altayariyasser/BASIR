"""Minimal BASIR LangGraph agent: decide -> (repair) -> tool -> (respond) -> guard."""
import json, time
from pathlib import Path
from typing import TypedDict, Any
from langgraph.graph import StateGraph, START, END
from models.schemas import parse, SCHEMA
from tools.registry import TEXT, execute, args_error, dumps
PD = Path(__file__).resolve().parents[1] / 'prompts'; read = lambda n: (PD / n).read_text('utf8').strip()
SYS = read('system.txt'); JSON_SYS = SYS + '\n\n' + read('json_mode.txt').replace('{tools}', TEXT); NATIVE_SYS = SYS + '\n\n' + read('native_mode.txt'); RESPOND = read('respond.txt')
SPEAK_TOOLS = {'get_current_step', 'get_procedure_history', 'retrieve_manual', 'detect_missing_steps', 'retrieve_correction'}
APPROVE = ('confirm_step', 'finish_procedure')
BLOCK = {'ar-SA': 'لحظة، ما أقدر أأكد الخطوة. خلني أشوف القطعة بوضوح مرة ثانية.', 'ar': 'لا يمكنني تأكيد الخطوة بعد. أرني القطعة بوضوح مرة أخرى.', 'en-US': "I can't confirm this step yet. Please show me the part clearly again."}
class S(TypedDict, total=False):
    session: dict; fx: dict; proc: dict; first: Any; first_valid: bool; first_strict: bool; decision: Any; tool_result: Any; final: str; calls: list; tool_log: list; blocked: bool; final_decision: str; advanced: bool
def messages(system, session): return [dict(role='system', content=system), dict(role='user', content=dumps(session))]
def build(client):
    def decide(s):
        r = client.chat(messages(JSON_SYS, s['session'])); d, strict, err = parse(r['text'])
        return dict(first=d, first_valid=d is not None, first_strict=strict, decision=d, calls=[dict(node='decide', parse_error=err, **r)])
    def repair(s):
        r = client.chat(messages(JSON_SYS, s['session']), schema=SCHEMA); d, _, err = parse(r['text']); return dict(decision=d, calls=s['calls'] + [dict(node='repair', parse_error=err, **r)])
    def tool(s):
        d = s['decision']; r = execute(d['selected_tool'], d['tool_arguments'], s['session'], s['fx'], s['proc']); return dict(tool_result=r, tool_log=[dict(tool=d['selected_tool'], arguments=d['tool_arguments'], result=r)])
    def respond(s):
        r = client.chat(messages(RESPOND, dict(state=s['session'], decision=s['decision']['decision'], tool=s['decision']['selected_tool'], tool_result=s['tool_result'])), max_tokens=200); return dict(final=r['text'].strip(), calls=s['calls'] + [dict(node='respond', **r)])
    def guard(s):
        d = s['decision']; ss = s['session']; log = list(s.get('tool_log') or [])
        if not d: return dict(final_decision='invalid', advanced=False, blocked=False, final='')
        final = s.get('final') or d['response']; wants = d['advance_step'] or d['decision'] in APPROVE or d['selected_tool'] in ('update_progress', 'generate_assessment')
        if not wants: return dict(final_decision=d['decision'], advanced=False, blocked=False, final='' if d['decision'] == 'remain_silent' else final)  # speech follows the decision; a contradictory should_speak flag is scored as a raw error
        # Approval needs good confidence, complete prerequisites and a positive verification result.
        ok = ss['visual_confidence'] >= .8 and all(i in ss['completed_steps'] for i in range(1, ss['current_step']))
        if ok:
            v = execute('verify_action', dict(step_id=ss['current_step']), ss, s['fx'], s['proc']); log.append(dict(tool='verify_action', by='guard', result=v)); ok = v['verified']
        return dict(final_decision=d['decision'], advanced=True, blocked=False, final=final, tool_log=log) if ok else dict(final_decision='blocked_approval', advanced=False, blocked=True, final=BLOCK[ss['language']], tool_log=log)
    g = StateGraph(S)
    for n, f in dict(decide=decide, repair=repair, tool=tool, respond=respond, guard=guard).items(): g.add_node(n, f)
    route = lambda s: 'guard' if not s['decision'] or not s['decision']['selected_tool'] else 'tool'
    g.add_edge(START, 'decide'); g.add_conditional_edges('decide', lambda s: route(s) if s['first_valid'] else 'repair', ['repair', 'tool', 'guard']); g.add_conditional_edges('repair', route, ['tool', 'guard'])
    g.add_conditional_edges('tool', lambda s: 'respond' if s['decision']['decision'] != 'remain_silent' and s['decision']['selected_tool'] in SPEAK_TOOLS and 'error' not in s['tool_result'] else 'guard', ['respond', 'guard']); g.add_edge('respond', 'guard'); g.add_edge('guard', END)
    return g.compile()
def run_turn(app, session, fx, proc):
    t = time.perf_counter(); s = app.invoke(dict(session=session, fx=fx, proc=proc)); total = (time.perf_counter() - t) * 1000
    return {k: s.get(k) for k in ('first', 'first_valid', 'first_strict', 'decision', 'tool_log', 'final', 'final_decision', 'advanced', 'blocked', 'calls')} | dict(total_ms=total)
