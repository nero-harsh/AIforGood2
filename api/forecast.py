"""
Bridge health forecast: expected coverage vs demand → safe/watch/critical tier.
"""
import os
from datetime import datetime, timedelta, timezone

HORIZON_DAYS = int(os.environ.get('HORIZON_DAYS', '30'))
TODAY = datetime.now(timezone.utc).replace(tzinfo=None)


def bridge_health(bridge_id: str, df, store, H: int = None) -> dict:
    if H is None:
        H = HORIZON_DAYS
    horizon_end = TODAY + timedelta(days=H)

    roster = df[df['bridge_id'] == bridge_id].copy()
    if roster.empty:
        return {'bridge_id': bridge_id, 'tier': 'unknown', 'error': 'no data'}

    # Demand: transfusions due in horizon
    demand = 0.0
    reasons = []
    patient_rows = roster[roster['role'] == 'Patient']
    for _, row in patient_rows.iterrows():
        nxt = row.get('expected_next_transfusion_date_dt')
        qty = float(row.get('quantity_required_n', 1.0))
        if nxt is not None and TODAY <= nxt <= horizon_end:
            demand += qty

    # Estimate from frequency if no explicit transfusion dates
    if demand == 0 and not patient_rows.empty:
        freq = float(patient_rows.iloc[0].get('frequency_in_days_n', 21) or 21)
        if freq <= 0:
            freq = 21
        demand = max(1.0, H / freq)

    # Supply: eligible donors in horizon weighted by (1 - p_churn)
    supply = 0.0
    donor_rows = roster[roster['role'].isin(['Bridge Donor', 'Emergency Donor'])]
    eligible_count = 0
    high_churn_count = 0

    for _, row in donor_rows.iterrows():
        uid = str(row['user_id'])
        # Is donor eligible within horizon?
        ned = row.get('next_eligible_date_dt')
        currently_eligible = int(row.get('is_eligible', 0)) == 1
        eligible_soon = ned is not None and ned <= horizon_end

        if currently_eligible or eligible_soon:
            p_churn, _ = store.get_churn(uid)
            supply += (1 - (p_churn if p_churn is not None else 0.5))
            eligible_count += 1
            if p_churn > 0.6:
                high_churn_count += 1

    coverage_ratio = supply / demand if demand > 0 else 1.0

    if coverage_ratio >= 1.0:
        tier = 'safe'
    elif coverage_ratio >= 0.5:
        tier = 'watch'
    else:
        tier = 'critical'

    tier_reasons = []
    if eligible_count < 3:
        tier_reasons.append(f'only {eligible_count} eligible donors in {H}d')
    if high_churn_count > 0:
        tier_reasons.append(f'{high_churn_count} donors at high churn risk')
    if coverage_ratio < 1:
        tier_reasons.append(f'expected coverage {coverage_ratio:.0%} of demand')

    bridge_bg = ''
    bgs = roster['bridge_blood_group'].dropna()
    bgs = bgs[bgs != '']
    if not bgs.empty:
        bridge_bg = bgs.iloc[0]

    return {
        'bridge_id': bridge_id,
        'tier': tier,
        'demand': round(demand, 1),
        'supply': round(supply, 2),
        'coverage_ratio': round(coverage_ratio, 3),
        'eligible_count': eligible_count,
        'high_churn_count': high_churn_count,
        'total_donors': len(donor_rows),
        'horizon_days': H,
        'bridge_blood_group': bridge_bg,
        'reasons': tier_reasons,
    }


def forecast_all(df, store) -> list:
    bridge_ids = df[df['bridge_id'] != '']['bridge_id'].unique()
    results = []
    for bid in bridge_ids:
        h = bridge_health(bid, df, store)
        results.append(h)
    tier_order = {'critical': 0, 'watch': 1, 'safe': 2, 'unknown': 3}
    results.sort(key=lambda x: (tier_order.get(x['tier'], 3), x.get('coverage_ratio', 1)))
    return results
