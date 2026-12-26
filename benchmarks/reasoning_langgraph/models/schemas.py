from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, ValidationError
import json, re
Decision = Literal['confirm_step', 'correct_mistake', 'explain_missing_step', 'request_better_view', 'retrieve_information', 'answer_question', 'ask_clarification', 'remain_silent', 'escalate_to_supervisor', 'finish_procedure']
Tool = Literal['get_current_step', 'get_procedure_history', 'retrieve_manual', 'get_visual_observation', 'verify_action', 'detect_missing_steps', 'retrieve_correction', 'request_better_view', 'update_progress', 'generate_assessment', 'ask_for_clarification', 'speak_response']
class AgentDecision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    decision: Decision
    selected_tool: Optional[Tool]
    tool_arguments: dict
    advance_step: bool
    should_speak: bool
    response: str
    evidence_ids: list[str]
# Constrained-decoding schema. Argument names are limited to real ones; per-tool validity is still checked afterwards.
SCHEMA = dict(type='object', additionalProperties=False, required=list(AgentDecision.model_fields), properties=dict(
    decision=dict(type='string', enum=list(Decision.__args__)), selected_tool=dict(anyOf=[dict(type='string', enum=list(Tool.__args__)), dict(type='null')]),
    tool_arguments=dict(type='object', additionalProperties=False, properties=dict(step_id=dict(type='integer'), query=dict(type='string'), reason=dict(type='string'), question=dict(type='string'), text=dict(type='string'))),
    advance_step=dict(type='boolean'), should_speak=dict(type='boolean'), response=dict(type='string'), evidence_ids=dict(type='array', items=dict(type='string'))))
def parse(text):
    """Return (decision dict or None, strict_valid, error). Code fences are tolerated for reading but are not strictly valid."""
    raw = (text or '').strip(); body = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw)
    try: return AgentDecision.model_validate(json.loads(body)).model_dump(), body == raw, None
    except (ValueError, ValidationError) as e: return None, False, str(e).replace('\n', ' ')[:200]
