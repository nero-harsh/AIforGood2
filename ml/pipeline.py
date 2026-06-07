"""
Data pipeline: load, clean, normalize, derive features from Dataset.csv.
"""
import os
import re
from datetime import datetime, timezone
import pandas as pd
from dateutil import parser as dateparser

DATA_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'Dataset.csv')
TODAY = datetime.now(timezone.utc).replace(tzinfo=None)

BG_MAP = {
    'a positive': 'A+', 'a+': 'A+', 'a pos': 'A+',
    'a negative': 'A-', 'a-': 'A-', 'a neg': 'A-',
    'b positive': 'B+', 'b+': 'B+', 'b pos': 'B+',
    'b negative': 'B-', 'b-': 'B-', 'b neg': 'B-',
    'o positive': 'O+', 'o+': 'O+', 'o pos': 'O+',
    'o negative': 'O-', 'o-': 'O-', 'o neg': 'O-',
    'ab positive': 'AB+', 'ab+': 'AB+', 'ab pos': 'AB+',
    'ab negative': 'AB-', 'ab-': 'AB-', 'ab neg': 'AB-',
}

def _strip_hex(val: str) -> str:
    if val.startswith('\\x') or val.startswith('\x5cx'):
        return val[2:]
    return val

def _parse_date(val: str):
    if not val or val.strip() == '':
        return None
    try:
        d = dateparser.parse(val, dayfirst=False)
        return d.replace(tzinfo=None) if d else None
    except Exception:
        return None

def _normalize_bg(val: str):
    if not val:
        return None
    key = val.strip().lower()
    if 'do not know' in key or 'unknown' in key or key == '':
        return None
    return BG_MAP.get(key)

def _to_float(val: str, default=None):
    try:
        return float(str(val).strip())
    except Exception:
        return default

def load_clean() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH, dtype=str, keep_default_na=False)

    # Strip hex prefix from ids
    df['user_id'] = df['user_id'].apply(_strip_hex)
    df['bridge_id'] = df['bridge_id'].apply(_strip_hex)

    # Dedup on user_id (keep first)
    df = df.drop_duplicates(subset='user_id', keep='first').reset_index(drop=True)

    # Normalize blood_group
    df['blood_group_norm'] = df['blood_group'].apply(_normalize_bg)
    df['bg_unknown'] = df['blood_group_norm'].isna().astype(int)

    # Parse dates
    for col in ['registration_date', 'last_donation_date', 'next_eligible_date',
                'last_transfusion_date', 'expected_next_transfusion_date', 'last_bridge_donation_date']:
        df[col + '_dt'] = df[col].apply(_parse_date)

    # Drop last_donation_date in the future
    mask_future = df['last_donation_date_dt'].apply(lambda d: d is not None and d > TODAY)
    df.loc[mask_future, 'last_donation_date_dt'] = None

    # Coerce numerics
    for col in ['total_calls', 'calls_to_donations_ratio', 'donations_till_date', 'frequency_in_days']:
        df[col + '_n'] = df[col].apply(lambda v: _to_float(v, 0.0))

    df['cycle_of_donations_n'] = df['cycle_of_donations'].apply(lambda v: _to_float(v, 0.0))
    df['cycle_of_donations_n'] = df['cycle_of_donations_n'].clip(lower=0, upper=3650)

    df['quantity_required_n'] = df['quantity_required'].apply(lambda v: _to_float(v, 1.0))

    # Derived features
    df['days_since_last_donation'] = df['last_donation_date_dt'].apply(
        lambda d: (TODAY - d).days if d is not None else 9999
    )
    df['days_since_registration'] = df['registration_date_dt'].apply(
        lambda d: (TODAY - d).days if d is not None else 0
    )

    # Eligibility: status == eligible OR next_eligible_date <= today
    def _is_eligible(row):
        if str(row['eligibility_status']).strip().lower() == 'eligible':
            return 1
        ned = row['next_eligible_date_dt']
        if ned is not None and ned <= TODAY:
            return 1
        return 0

    df['is_eligible'] = df.apply(_is_eligible, axis=1)

    # has_history: calls_to_donations_ratio or donations_till_date present & non-zero
    df['has_history'] = (
        (df['calls_to_donations_ratio_n'] > 0) | (df['donations_till_date_n'] > 0)
    ).astype(int)

    # Latitude / longitude as float
    df['lat'] = df['latitude'].apply(lambda v: _to_float(v))
    df['lon'] = df['longitude'].apply(lambda v: _to_float(v))

    return df


def bridges(df: pd.DataFrame = None) -> list:
    if df is None:
        df = load_clean()
    bridge_ids = df[df['bridge_id'] != '']['bridge_id'].unique().tolist()
    return bridge_ids


def roster(bridge_id: str, df: pd.DataFrame = None) -> pd.DataFrame:
    if df is None:
        df = load_clean()
    return df[df['bridge_id'] == bridge_id].copy()


if __name__ == '__main__':
    df = load_clean()
    print(f"Rows after dedup: {len(df)}")
    print(f"Bridges: {len(bridges(df))}")
    print(f"Eligible donors: {df['is_eligible'].sum()}")
    print(f"Blood groups: {df['blood_group_norm'].value_counts().to_dict()}")
    print(f"Active/Inactive: {df['user_donation_active_status'].value_counts().to_dict()}")
