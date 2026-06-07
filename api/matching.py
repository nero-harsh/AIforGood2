"""
Donor matching: Gate1 compatibility → Gate2 eligibility → weighted score.
Score = W1*proximity + W2*(1-p_churn) + W3*fairness
"""
import math
import os

W1 = float(os.environ.get('W1', '0.35'))
W2 = float(os.environ.get('W2', '0.40'))
W3 = float(os.environ.get('W3', '0.25'))
FAIRNESS_CALL_CAP = float(os.environ.get('FAIRNESS_CALL_CAP', '10'))


def _haversine(lat1, lon1, lat2, lon2) -> float:
    if None in (lat1, lon1, lat2, lon2):
        return 50.0
    R = 6371
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def rank_donors(bridge_id: str, df, store, top_n: int = 5, bridge_bg: str = None) -> list:
    """
    df: full clean dataframe
    store: Store instance
    bridge_bg: recipient blood group (bridge_blood_group)
    Returns list of donor dicts ranked by score.
    """
    from api.compat import compatible_donor_types

    roster = df[df['bridge_id'] == bridge_id].copy()
    if roster.empty:
        return []

    # Bridge reference point: use first patient row or median of bridge
    patient_rows = roster[roster['role'] == 'Patient']
    if not patient_rows.empty:
        ref_lat = patient_rows.iloc[0]['lat']
        ref_lon = patient_rows.iloc[0]['lon']
    else:
        ref_lat = roster['lat'].median()
        ref_lon = roster['lon'].median()

    if bridge_bg is None:
        bgs = roster['bridge_blood_group'].dropna()
        bgs = bgs[bgs != '']
        bridge_bg = bgs.iloc[0] if not bgs.empty else None

    compatible = compatible_donor_types(bridge_bg) if bridge_bg else None

    # Normalize bridge_bg variants
    from ml.pipeline import BG_MAP
    if bridge_bg:
        bridge_bg_norm = BG_MAP.get(bridge_bg.strip().lower(), bridge_bg)
        compatible = compatible_donor_types(bridge_bg_norm)

    donors = roster[roster['role'].isin(['Bridge Donor', 'Emergency Donor'])].copy()
    results = []

    for _, row in donors.iterrows():
        uid = str(row['user_id'])
        donor_bg = row.get('blood_group_norm')

        # Gate 1: blood compatibility
        if compatible and donor_bg and donor_bg not in compatible:
            continue

        # Gate 2: eligibility
        if int(row.get('is_eligible', 0)) == 0:
            continue

        p_churn, churn_reasons = store.get_churn(uid)

        dist_km = _haversine(ref_lat, ref_lon, row.get('lat'), row.get('lon'))
        proximity = max(0.0, 1.0 - dist_km / 50.0)

        total_calls = float(row.get('total_calls_n', 0))
        fairness = max(0.0, 1.0 - total_calls / FAIRNESS_CALL_CAP)
        demoted = total_calls >= FAIRNESS_CALL_CAP

        score = W1 * proximity + W2 * (1 - p_churn) + W3 * fairness

        reasons = []
        if proximity > 0.8:
            reasons.append('nearby')
        if p_churn < 0.3:
            reasons.append('low-churn-risk')
        if fairness > 0.7:
            reasons.append('fresh-not-over-asked')
        if demoted:
            reasons.append('fairness-demoted: over-asked')

        results.append({
            'donor_id': uid,
            'score': round(score, 4),
            'distance_km': round(dist_km, 1),
            'p_churn': round(p_churn, 3),
            'total_calls': int(total_calls),
            'fairness': round(fairness, 3),
            'proximity': round(proximity, 3),
            'blood_group': donor_bg,
            'is_eligible': int(row.get('is_eligible', 0)),
            'demoted_for_fairness': demoted,
            'reasons': reasons + churn_reasons,
        })

    results.sort(key=lambda x: -x['score'])
    return results[:top_n]
