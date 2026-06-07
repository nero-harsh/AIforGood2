import os
from typing import TypedDict, Annotated, Sequence
import operator
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, AIMessage
from langgraph.graph import StateGraph, END
from api.comms.llm import _get_llm, LLM_BACKEND
from api.orchestrator.states import State

# --- Agent State ---
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    need: dict
    donor_id: str
    hospital_name: str
    blood_group: str
    reply_action: dict
    escalate: bool


def _build_system_prompt(state: AgentState) -> str:
    hosp = state.get("hospital_name", "the local blood bank")
    bg = state.get("blood_group", "blood")
    return (
        f"You are Saarathi, the AI Concierge for Blood Warriors NGO.\n"
        f"A donor has asked a question regarding a donation request for {bg} blood at {hosp}.\n"
        f"Your goal is to answer their question briefly, warmly, and clearly.\n"
        f"Common info: \n"
        f"- Time taken: ~30-45 minutes.\n"
        f"- Eligibility: Must be over 18, weight > 45kg, no tattoos in last 6 months.\n"
        f"- Location: {hosp}. We will send exact maps once confirmed.\n"
        f"- Process: Register -> Quick HB check -> Donate -> Rest 10 mins with juice.\n"
        f"If the question is completely unrelated or you cannot answer it, reply exactly with 'ESCALATE'.\n"
        f"Otherwise, reply directly to the donor. Be very concise (WhatsApp friendly)."
    )


def node_answer(state: AgentState):
    """Generates the answer or decides to escalate."""
    # Fallback for mock testing
    if LLM_BACKEND == 'mock':
        last_msg = state['messages'][-1].content.lower()
        if 'where' in last_msg or 'location' in last_msg:
            answer = f"The donation is at {state.get('hospital_name', 'the hospital')}."
        elif 'time' in last_msg or 'long' in last_msg:
            answer = "The donation process takes about 30-45 minutes."
        else:
            answer = "ESCALATE"
        
        if answer == "ESCALATE":
            return {"escalate": True}
        return {"messages": [AIMessage(content=answer)], "escalate": False}

    llm = _get_llm('translate')
    sys_prompt = SystemMessage(content=_build_system_prompt(state))
    messages = [sys_prompt] + state['messages']
    
    try:
        response = llm.invoke(messages)
        content = response.content.strip()
        if "ESCALATE" in content.upper():
            return {"escalate": True}
        return {"messages": [response], "escalate": False}
    except Exception:
        return {"escalate": True}


def node_action(state: AgentState):
    """Constructs the SendMessage action if we have a valid reply."""
    if state.get("escalate"):
        return state
    
    last_ai_msg = state['messages'][-1].content
    action = {
        'type': 'SendMessage',
        'to': state['donor_id'],
        'template': 'custom',
        'slots': {'message': last_ai_msg}
    }
    return {"reply_action": action}


def should_escalate(state: AgentState):
    if state.get("escalate"):
        return "escalate"
    return "reply"


# --- Build LangGraph ---
workflow = StateGraph(AgentState)
workflow.add_node("answer", node_answer)
workflow.add_node("action", node_action)

workflow.set_entry_point("answer")
workflow.add_conditional_edges(
    "answer",
    should_escalate,
    {
        "escalate": END,
        "reply": "action"
    }
)
workflow.add_edge("action", END)

concierge_app = workflow.compile()


def handle_donor_question(need: dict, donor_id: str, question_text: str, store, actions: list) -> tuple[str, list]:
    """
    Invokes the LangGraph AI Concierge.
    If it escalates, returns NEEDS_TRIAGE.
    If it replies, appends SendMessage action and remains in DONOR_ASKED.
    """
    state_input: AgentState = {
        "messages": [HumanMessage(content=question_text)],
        "need": need,
        "donor_id": donor_id,
        "hospital_name": need.get("hospital_name", "the hospital"),
        "blood_group": need.get("blood_group", "blood"),
        "reply_action": {},
        "escalate": False
    }

    result = concierge_app.invoke(state_input)
    
    if result.get("escalate"):
        # Triage fallback
        from api.orchestrator.engine import _triage
        return _triage(need, store, actions, 'donor_question_unanswered')
    
    # Send the answer and stay in DONOR_ASKED state
    if result.get("reply_action"):
        actions.append(result["reply_action"])
        
        # Log the bot's outbound message
        import uuid
        from api.orchestrator.engine import _now, _eta, REPLY_TIMEOUT_H
        store.save_message({
            'msg_id':        str(uuid.uuid4()),
            'need_id':       need['need_id'],
            'donor_id':      donor_id,
            'direction':     'outbound',
            'raw_text':      result["reply_action"]["slots"]["message"],
            'channel':       'sim',
            'created_at':    _now(),
        })

        # Keep state DONOR_ASKED but reset timeout
        need['next_action_at'] = _eta(hours=REPLY_TIMEOUT_H)
        store.save_need(need)
        return State.DONOR_ASKED, actions

    return State.DONOR_ASKED, actions
