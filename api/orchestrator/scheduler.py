"""
Proactive Need creation: scan bridge transfusion dates and raise Needs
for bridges due within HORIZON_DAYS that don't yet have an active Need.
"""
import os
import uuid
from datetime import datetime, timedelta

HORIZON_DAYS = int(os.environ.get('HORIZON_DAYS', '30'))


def create_due_needs(df, store) -> list[str]:
    """
    Returns list of newly created need_ids.
    Only operates on the 786 bridge rows (rows with bridge_id set).
    """
    today   = datetime.utcnow()
    horizon = today + timedelta(days=HORIZON_DAYS)

    # bridge_ids that already have an active (non-terminal) need
    existing = {n['bridge_id'] for n in store.list_needs()
                if n['state'] not in ('CLOSED_LOGGED', 'FAILED')}

    bridge_rows = df[df['bridge_id'].str.strip() != '']
    created = []

    for bridge_id, group in bridge_rows.groupby('bridge_id'):
        if bridge_id in existing:
            continue
        dates = group['expected_next_transfusion_date_dt'].dropna().tolist()
        dates = [d for d in dates if isinstance(d, datetime)]
        if not dates:
            continue
        due = min(dates)
        # Include overdue (past) bridges — they are highest priority
        if due > horizon:
            continue

        bgs = group['bridge_blood_group'].dropna()
        bgs = bgs[bgs.str.strip() != '']
        blood_group = bgs.iloc[0] if not bgs.empty else None

        need_id = str(uuid.uuid4())
        store.save_need({
            'need_id':       need_id,
            'bridge_id':     bridge_id,
            'blood_group':   blood_group,
            'due_date':      due.isoformat(),
            'state':         'NEED_RAISED',
            'autonomy_mode': 'approve',
            'next_action':   {'type': 'SELECT_CANDIDATE',
                              'description': 'Select best donor from bridge roster'},
            'next_action_at': today.isoformat(),
            'created_at':    today.isoformat(),
        })
        created.append(need_id)

    return created
