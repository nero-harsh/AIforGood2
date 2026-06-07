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


def trigger_retention_nudges(df, store) -> int:
    """
    Scans the donor database for donors with high churn risk (p_churn > 0.6).
    If they are exactly 21 days away from their next eligible date, 
    we trigger a WhatsApp retention nudge to re-engage them.
    Returns the number of nudges triggered.
    """
    today = datetime.utcnow()
    target_date_max = today + timedelta(days=21)
    target_date_min = today + timedelta(days=20)
    
    donor_rows = df[df['role'].isin(['Bridge Donor', 'Emergency Donor'])]
    nudges_sent = 0

    for _, row in donor_rows.iterrows():
        uid = str(row['user_id'])
        ned = row.get('next_eligible_date_dt')
        
        if ned is None or not isinstance(ned, datetime):
            continue
            
        # Is the next eligible date exactly 21 days away?
        if target_date_min <= ned <= target_date_max:
            p_churn, _ = store.get_churn(uid)
            if p_churn and p_churn > 0.6:
                # Log the nudge
                store.log_audit('system', 'RETENTION_NUDGE', donor_id=uid, reason='high_churn_21d_forecast')
                
                # Create a pseudo-message out to them (simulate WhatsApp template dispatch)
                import uuid
                store.save_message({
                    'msg_id':        str(uuid.uuid4()),
                    'need_id':       'retention-nudge',
                    'donor_id':      uid,
                    'direction':     'outbound',
                    'raw_text':      f"Hi! You're eligible to donate again in 3 weeks. You have the power to save lives. Please consider registering for an upcoming drive.",
                    'channel':       'sim',
                    'created_at':    today.isoformat(),
                })
                nudges_sent += 1
                
    return nudges_sent

