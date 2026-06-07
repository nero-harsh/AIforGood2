"""
Simulate-day: fast-forward a scripted demo scenario.
All conversations and bank confirmations are SIMULATED and labelled as such.
No real donor replies exist in the dataset.
"""
import uuid
from datetime import datetime

from api.orchestrator.states import Trigger


def seed_centers(store) -> list:
    """Seed blood bank centers. No center table exists in the CSV — labelled SEEDED."""
    centers = [
        {
            'center_id':   'seed-center-hyd-1',
            'name':        'City Blood Bank — Hyderabad [SEEDED]',
            'lat':         17.4065,
            'lon':         78.4772,
            'blood_groups': ['A+', 'B+', 'O+', 'AB+', 'A-', 'B-', 'O-', 'AB-'],
        },
        {
            'center_id':   'seed-center-hyd-2',
            'name':        'Care Hospital Blood Bank — Hyderabad [SEEDED]',
            'lat':         17.4239,
            'lon':         78.4738,
            'blood_groups': ['A+', 'B+', 'O+', 'AB+'],
        },
    ]
    for c in centers:
        store.save_center(c)
    return centers


def seed_consent(needs, df, store) -> None:
    """Grant consent for bridge roster donors. Labelled SEEDED for demo."""
    for need in needs:
        bridge_rows = df[df['bridge_id'] == need['bridge_id']]
        for _, row in bridge_rows.iterrows():
            store.set_consent(str(row['user_id']), 'granted')


# Scripted reply paths (labelled SIMULATED)
_PATHS = [
    ('YES_PATH',       'en', 'Yes I can donate this week'),
    ('NO_ESCALATE',    'hi', 'nahi bhai abhi busy hoon'),
    ('LATER_PATH',     'en', 'maybe next thursday?'),
    ('AMBIGUOUS_PATH', 'en', 'I had fever last week but feeling okay now'),
]


def run_simulate_day(store, df) -> dict:
    """
    Drive 4 Need paths to completion in ~seconds.
    Returns a summary dict. All conversations labelled [SIMULATED].
    """
    from api.orchestrator.engine import advance
    from api.orchestrator.scheduler import create_due_needs

    seed_centers(store)

    # Use existing NEED_RAISED needs, or create some from data
    needs = store.list_needs(state='NEED_RAISED')
    if not needs:
        created_ids = create_due_needs(df, store)
        needs = [store.get_need(nid) for nid in created_ids if store.get_need(nid)]
    if not needs:
        # Fall back to any active non-terminal needs
        needs = [n for n in store.list_needs()
                 if n['state'] not in ('CLOSED_LOGGED', 'FAILED')]

    seed_consent(needs, df, store)

    results = {}
    for i, need in enumerate(needs[:4]):
        path_name, lang, reply_text = _PATHS[i % len(_PATHS)]
        need_id = need['need_id']
        events = []

        def step(trigger, payload=None):
            try:
                s, acts = advance(need_id, trigger, payload or {}, df, store)
                events.append({'trigger': trigger, 'state': s,
                               'actions': [a['type'] for a in acts]})
                return s
            except Exception as e:
                events.append({'trigger': trigger, 'error': str(e)})
                return None

        # Drive: NEED_RAISED → select → approve → ask → reply → (chain)
        step(Trigger.INIT)
        refreshed = store.get_need(need_id)
        if refreshed and refreshed['state'] == 'AWAITING_APPROVAL':
            step(Trigger.APPROVE)
        step(Trigger.REPLY, {'text': reply_text, 'lang': lang, 'channel': 'sim'})

        # For YES path auto-advances through scheduling → bank notify
        # Simulate bank confirmation
        refreshed = store.get_need(need_id)
        if refreshed and refreshed['state'] == 'BLOOD_BANK_NOTIFIED':
            step(Trigger.BANK_CONFIRM)

        results[need_id] = {
            'path':      path_name,
            'reply':     f'[SIMULATED] {reply_text}',
            'final_state': store.get_need(need_id)['state'] if store.get_need(need_id) else 'unknown',
            'events':    events,
            'simulated': True,
        }

    return {
        'simulated':    True,
        'note':         '[SIMULATED] Scripted replies — no real donor conversations in the dataset.',
        'needs_driven': len(results),
        'results':      results,
        'ts':           datetime.utcnow().isoformat(),
    }
