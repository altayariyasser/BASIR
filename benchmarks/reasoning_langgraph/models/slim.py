"""Simplified decision schema. The model proposes; application code derives the tool, speech and progress."""
import json, re
from typing import Literal
from pydantic import BaseModel, ConfigDict, ValidationError
from models.schemas import Decision
Reason = Literal['matches_requirement', 'wrong_attribute', 'wrong_part', 'earlier_step_missing', 'view_not_usable', 'conflicting_evidence', 'work_in_progress', 'recently_corrected', 'trainee_question', 'needs_manual', 'unclear_speech', 'cannot_be_seen_by_camera']
class SlimDecision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    decision: Decision
    step_id: int
    evidence_ids: list[str]
    reason_code: Reason
    response: str
SLIM_SCHEMA = dict(type='object', additionalProperties=False, required=list(SlimDecision.model_fields), properties=dict(decision=dict(type='string', enum=list(Decision.__args__)), step_id=dict(type='integer'), evidence_ids=dict(type='array', items=dict(type='string')), reason_code=dict(type='string', enum=list(Reason.__args__)), response=dict(type='string')))
def parse_slim(text):
    raw = (text or '').strip(); body = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw)
    try: return SlimDecision.model_validate(json.loads(body)).model_dump(), body == raw, None
    except (ValueError, ValidationError) as e: return None, False, str(e).replace('\n', ' ')[:200]
ROUTE = dict(confirm_step='update_progress', correct_mistake='retrieve_correction', explain_missing_step='detect_missing_steps', request_better_view='request_better_view', retrieve_information='retrieve_manual', answer_question=None, ask_clarification='ask_for_clarification', remain_silent=None, escalate_to_supervisor='speak_response', finish_procedure='generate_assessment')
def tool_for(d, speech=''):
    """Deterministic routing: the tool and its arguments follow from the decision."""
    k = d['decision']; t = ROUTE[k]; r = d['response']
    a = {'update_progress': dict(step_id=d['step_id']), 'retrieve_correction': dict(step_id=d['step_id']), 'request_better_view': dict(reason=r), 'retrieve_manual': dict(query=speech or r), 'ask_for_clarification': dict(question=r), 'speak_response': dict(text=r)}.get(t, {})
    return t, a
