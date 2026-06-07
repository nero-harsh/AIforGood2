"""
Score every donor with p_churn and write to the store.
Run after churn.py has created model.pkl.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ml.pipeline import load_clean
from ml.churn import score_donor
from api.store import get_store

def run():
    store = get_store()
    df = load_clean()
    donors = df[df['role'].isin(['Bridge Donor', 'Emergency Donor'])].copy()
    count = 0
    for _, row in donors.iterrows():
        p_churn, reasons = score_donor(row.to_dict())
        store.set_churn(str(row['user_id']), p_churn, reasons)
        count += 1
    print(f"Prescored {count} donors.")

if __name__ == '__main__':
    run()
