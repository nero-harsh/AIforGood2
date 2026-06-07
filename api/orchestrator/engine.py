"""
Need state machine engine.
advance(need_id, trigger, payload, df, store) -> (new_state: str, actions: list[dict])

The engine is a pure function over the store — it never performs side effects
directly. All side effects are returned as Action dicts for the caller to execute.
LLM output is data only; it can never trigger an action (prompt-injection safe).
"""
import os
import uuid
from datetime import datetime, timedelta

from api.orchestrator.states import State, Trigger, TERMINAL_STATES

REPLY_TIMEOUT_H = float(os.environ.get('REPLY_TIMEOUT_HOURS', '24'))


# ── Action helpers ─────────────────────────────────────────────────────────────

def _action(type_: str, **kw) -> dict:
    return {'type': type_, **kw}


def _now() -> str:
    return datetime.utcnow().isoformat()


def _eta(hours: float = 0) -> str:
    return (datetime.utcnow() + timedelta(hours=hours)).isoformat()


def _push(need: dict, event: dict) -> None:
    need.setdefault('history', []).append({**event, 'ts': _now()})


# ── Public API ─────────────────────────────────────────────────────────────────

def advance(need_id: str, trigger: str, payload: dict, df, store) -> tuple[str, list]:
    need = store.get_need(need_id)
    if need is None:
        raise ValueError(f'Need {need_id!r} not found')

    state    = need['state']
    autonomy = need.get('autonomy_mode', 'approve')
    actions: list[dict] = []

    if state in TERMINAL_STATES:
        return state, []

    # ── NEED_RAISED ────────────────────────────────────────────────────────────
    if state == State.NEED_RAISED:
        candidate = _pick_candidate(need, df, store)
        if candidate is None:
            return _fail(need, store, actions, 'no_eligible_candidates')
        return _set_candidate(need, candidate, autonomy, df, store, actions)

    # ── CANDIDATE_SELECTED ────────────────────────────────────────────────────
    if state == State.CANDIDATE_SELECTED:
        if autonomy == 'auto':
            return _ask_donor(need, df, store, actions)
        return _require_approval(need, store, actions)

    # ── AWAITING_APPROVAL ─────────────────────────────────────────────────────
    if state == State.AWAITING_APPROVAL:
        if trigger in (Trigger.APPROVE, Trigger.INIT):
            return _ask_donor(need, df, store, actions)
        if trigger == Trigger.SKIP:
            return _next_candidate(need, df, store, actions, 'volunteer_skipped')
        if trigger == Trigger.EDIT:
            if payload:
                need.setdefault('next_action', {})['custom_message'] = payload.get('message', '')
            _push(need, {'from': state, 'to': state, 'trigger': 'EDIT'})
            store.save_need(need)
            return state, []
        if trigger == Trigger.TAKEOVER:
            return _triage(need, store, actions, 'volunteer_takeover')

    # ── DONOR_ASKED ───────────────────────────────────────────────────────────
    if state == State.DONOR_ASKED:
        if trigger == Trigger.TIMEOUT:
            return _next_candidate(need, df, store, actions, 'no_response')
        if trigger == Trigger.REPLY:
            return _process_reply(need, payload or {}, df, store, actions)

    # ── ELIGIBILITY_OK ────────────────────────────────────────────────────────
    if state == State.ELIGIBILITY_OK:
        return _schedule(need, df, store, actions)

    # ── SCHEDULED ─────────────────────────────────────────────────────────────
    if state == State.SCHEDULED:
        return _notify_bank(need, store, actions)

    # ── BLOOD_BANK_NOTIFIED ───────────────────────────────────────────────────
    if state == State.BLOOD_BANK_NOTIFIED:
        if trigger == Trigger.BANK_CONFIRM:
            return _confirm(need, store, actions)
        if trigger == Trigger.BANK_REJECT:
            return _next_candidate(need, df, store, actions, 'bank_rejected')

    # ── DONATION_CONFIRMED ────────────────────────────────────────────────────
    if state == State.DONATION_CONFIRMED:
        return _close(need, store, actions, 'success')

    # ── NEEDS_TRIAGE ──────────────────────────────────────────────────────────
    if state == State.NEEDS_TRIAGE and trigger == Trigger.TRIAGE_RESOLVE:
        intent = payload.get('intent', 'YES') if payload else 'YES'
        return _handle_intent(need, intent, payload or {}, df, store, actions)

    store.save_need(need)
    return need['state'], actions


# ── State transitions ─────────────────────────────────────────────────────────

def _set_candidate(need, candidate, autonomy, df, store, actions):
    need['current_donor_id'] = candidate['donor_id']
    need['state'] = State.CANDIDATE_SELECTED
    _push(need, {'from': State.NEED_RAISED, 'to': State.CANDIDATE_SELECTED,
                 'donor_id': candidate['donor_id']})
    need['next_action'] = {
        'type': 'SEND_ASK',
        'description': f"Send ask to donor {candidate['donor_id'][:10]}…",
        'donor_id': candidate['donor_id'],
    }
    need['next_action_at'] = _now()
    if autonomy == 'auto':
        return _ask_donor(need, df, store, actions)
    return _require_approval(need, store, actions)


def _require_approval(need, store, actions):
    need['state'] = State.AWAITING_APPROVAL
    _push(need, {'from': State.CANDIDATE_SELECTED, 'to': State.AWAITING_APPROVAL})
    actions.append(_action('RequireApproval',
        need_id=need['need_id'],
        donor_id=need.get('current_donor_id'),
        preview=need.get('next_action', {}).get('description', 'Send donation request'),
    ))
    store.save_need(need)
    return State.AWAITING_APPROVAL, actions


def _ask_donor(need, df, store, actions):
    from api.privacy.consent import can_contact
    from api.guardrails import check_guardrails

    donor_id = need.get('current_donor_id')
    if not can_contact(donor_id, store):
        return _next_candidate(need, df, store, actions, 'consent_revoked')
    viol = check_guardrails(donor_id, store)
    if viol:
        return _next_candidate(need, df, store, actions, viol)

    prev = need['state']
    need['state'] = State.DONOR_ASKED
    _push(need, {'from': prev, 'to': State.DONOR_ASKED, 'donor_id': donor_id})
    need['next_action'] = None
    need['next_action_at'] = _eta(hours=REPLY_TIMEOUT_H)
    actions.append(_action('SendMessage',
        to=donor_id, template='ask',
        slots={'blood_group': need.get('blood_group', ''), 'need_id': need['need_id']},
    ))
    store.save_need(need)
    return State.DONOR_ASKED, actions


def _process_reply(need, payload, df, store, actions):
    from api.comms.router import parse_reply
    from api.privacy.redact import redact

    raw  = payload.get('text', '')
    lang = payload.get('lang', 'en')
    donor_id = need.get('current_donor_id', '')

    result = parse_reply(raw, donor_id, lang, store)

    # Persist structured slots to donor profile — zero manual work required.
    # avail_date / defer_reason / defer_days flow in from L0 gazetteer or L2 LLM.
    if donor_id:
        slots = result.slots or {}
        profile_update = {}
        if slots.get('avail_date'):
            profile_update['next_donation_date'] = slots['avail_date']
        if slots.get('defer_reason'):
            profile_update['defer_reason'] = slots['defer_reason']
        if slots.get('defer_days') is not None:
            profile_update['defer_days'] = int(slots['defer_days'])
        if profile_update:
            store.upsert_donor_profile(donor_id, **profile_update)

    safe, _ = redact(raw, donor_id)
    store.save_message({
        'msg_id':        str(uuid.uuid4()),
        'need_id':       need['need_id'],
        'donor_id':      donor_id,
        'direction':     'inbound',
        'raw_text':      raw,
        'redacted_text': safe,
        'channel':       payload.get('channel', 'sim'),
        'intent':        result.intent,
        'slots':         result.slots,
        'llm_used':      result.llm_used,
        'created_at':    _now(),
    })

    _push(need, {'from': State.DONOR_ASKED, 'to': State.REPLY_PARSED,
                 'intent': result.intent, 'llm_used': result.llm_used, 'layer': result.layer})
    need['state'] = State.REPLY_PARSED
    store.save_need(need)
    
    # We pass the full payload including raw 'text' to handle_intent so the agent gets the question text
    return _handle_intent(need, result.intent, payload or {}, df, store, actions)


def _handle_intent(need, intent, slots, df, store, actions):
    from api.privacy.consent import opt_out

    if intent in ('STOP', 'OPT_OUT'):
        opt_out(need.get('current_donor_id'), store)
        return _close(need, store, actions, 'opt_out')

    if intent == 'YES':
        donor_rows = df[df['user_id'] == need.get('current_donor_id')]
        eligible = not donor_rows.empty and int(donor_rows.iloc[0].get('is_eligible', 0)) == 1
        if not eligible:
            return _triage(need, store, actions, 'eligibility_uncertain')
        _push(need, {'from': State.REPLY_PARSED, 'to': State.ELIGIBILITY_OK})
        need['state'] = State.ELIGIBILITY_OK
        store.save_need(need)
        return _schedule(need, df, store, actions)

    if intent == 'NO':
        return _next_candidate(need, df, store, actions, 'donor_declined')

    if intent == 'LATER':
        avail = slots.get('avail_date') if isinstance(slots, dict) else None
        _push(need, {'from': State.REPLY_PARSED, 'to': State.AWAITING_APPROVAL,
                     'reason': 'later', 'avail_date': avail})
        need['state'] = State.AWAITING_APPROVAL
        need['next_action_at'] = avail or _eta(hours=48)
        actions.append(_action('RequireApproval',
            need_id=need['need_id'],
            donor_id=need.get('current_donor_id'),
            preview=f"Donor said LATER — follow up {avail or 'in 48h'}",
        ))
        store.save_need(need)
        return State.AWAITING_APPROVAL, actions

    if intent == 'QUESTION':
        from api.orchestrator.agent import handle_donor_question
        # We need the raw text to pass to the agent. It's stored in the latest message.
        msg_text = "I have a question."
        if payload and isinstance(payload, dict) and 'text' in payload:
            msg_text = payload['text']
        return handle_donor_question(need, need.get('current_donor_id'), msg_text, store, actions)

    return _triage(need, store, actions, 'unclear_intent')


def _schedule(need, df, store, actions):
    donor_id  = need.get('current_donor_id')
    donor_row = df[df['user_id'] == donor_id]
    lat = float(donor_row.iloc[0]['lat']) if not donor_row.empty and donor_row.iloc[0]['lat'] else None
    lon = float(donor_row.iloc[0]['lon']) if not donor_row.empty and donor_row.iloc[0]['lon'] else None
    center = store.get_nearest_center(lat, lon, need.get('blood_group')) or {
        'center_id': 'seed-center-1', 'name': 'City Blood Bank (seeded)'}

    _push(need, {'from': State.ELIGIBILITY_OK, 'to': State.SCHEDULED,
                 'center': center.get('name')})
    need['state'] = State.SCHEDULED
    need['_center_id'] = center.get('center_id', 'seed-center-1')
    need['_center_name'] = center.get('name', 'City Blood Bank')
    actions.append(_action('SendMessage',
        to=donor_id, template='confirm_appointment',
        slots={'center': center['name'], 'date': 'next available slot'},
    ))
    store.save_need(need)
    return _notify_bank(need, store, actions)


def _notify_bank(need, store, actions):
    _push(need, {'from': State.SCHEDULED, 'to': State.BLOOD_BANK_NOTIFIED})
    need['state'] = State.BLOOD_BANK_NOTIFIED
    actions.append(_action('NotifyBank',
        need_id=need['need_id'],
        center_id=need.get('_center_id', 'seed-center-1'),
        donor_id=need.get('current_donor_id'),
        blood_group=need.get('blood_group'),
        center_name=need.get('_center_name', 'City Blood Bank'),
    ))
    store.save_need(need)
    return State.BLOOD_BANK_NOTIFIED, actions


def _confirm(need, store, actions):
    _push(need, {'from': State.BLOOD_BANK_NOTIFIED, 'to': State.DONATION_CONFIRMED})
    need['state'] = State.DONATION_CONFIRMED
    actions.append(_action('SendMessage',
        to=need.get('current_donor_id'), template='thanks', slots={}))
    store.save_need(need)
    return _close(need, store, actions, 'success')


def _close(need, store, actions, outcome='success'):
    _push(need, {'from': need['state'], 'to': State.CLOSED_LOGGED, 'outcome': outcome})
    need['state'] = State.CLOSED_LOGGED
    actions.append(_action('Close', need_id=need['need_id'], outcome=outcome))
    store.log_audit('system', 'CLOSED', need_id=need['need_id'], reason=outcome)
    donor_id = need.get('current_donor_id')
    if outcome == 'success' and donor_id:
        existing = store.get_donor_profile(donor_id) or {}
        store.upsert_donor_profile(
            donor_id,
            last_donation_date=_now()[:10],
            total_donations=int(existing.get('total_donations', 0)) + 1,
        )
    store.save_need(need)
    return State.CLOSED_LOGGED, actions


def _triage(need, store, actions, reason):
    _push(need, {'from': need['state'], 'to': State.NEEDS_TRIAGE, 'reason': reason})
    need['state'] = State.NEEDS_TRIAGE
    actions.append(_action('Escalate', need_id=need['need_id'], reason=reason))
    store.save_need(need)
    return State.NEEDS_TRIAGE, actions


def _fail(need, store, actions, reason):
    _push(need, {'from': need['state'], 'to': State.FAILED, 'reason': reason})
    need['state'] = State.FAILED
    actions.append(_action('Escalate', need_id=need['need_id'], reason=reason))
    store.save_need(need)
    return State.FAILED, actions


def _next_candidate(need, df, store, actions, reason):
    tried = list(need.get('tried_donors', []))
    if need.get('current_donor_id'):
        tried.append(need['current_donor_id'])
    need['tried_donors'] = tried
    _push(need, {'from': need['state'], 'to': State.CANDIDATE_SELECTED,
                 'reason': reason, 'skipped': need.get('current_donor_id')})

    candidate = _pick_candidate(need, df, store)
    if candidate is None:
        return _fail(need, store, actions, 'no_more_candidates')

    need['current_donor_id'] = candidate['donor_id']
    need['state'] = State.CANDIDATE_SELECTED
    need['next_action'] = {
        'type': 'SEND_ASK',
        'description': f"Send ask to donor {candidate['donor_id'][:10]}…",
        'donor_id': candidate['donor_id'],
    }
    need['next_action_at'] = _now()
    autonomy = need.get('autonomy_mode', 'approve')
    if autonomy == 'auto':
        return _ask_donor(need, df, store, actions)
    return _require_approval(need, store, actions)


def _pick_candidate(need, df, store):
    from api.matching import rank_donors
    tried = set(need.get('tried_donors', []))
    candidates = rank_donors(need['bridge_id'], df, store, top_n=15,
                             bridge_bg=need.get('blood_group'))
    return next((c for c in candidates if c['donor_id'] not in tried), None)
