"""
Train a churn model on real labels from the dataset.
Saves model.pkl, feature_meta.json, metrics.json to artifacts/.
"""
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    auc, classification_report, confusion_matrix, roc_auc_score
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ml.pipeline import load_clean

ARTIFACTS = os.path.join(os.path.dirname(__file__), '..', 'artifacts')
os.makedirs(ARTIFACTS, exist_ok=True)

NUM_FEATURES = [
    'total_calls_n', 'calls_to_donations_ratio_n', 'donations_till_date_n',
    'days_since_last_donation', 'days_since_registration', 'cycle_of_donations_n',
]
CAT_FEATURES = ['role', 'eligibility_status']

FEATURE_COLS = NUM_FEATURES + CAT_FEATURES


def build_model():
    df = load_clean()
    donors = df[df['role'].isin(['Bridge Donor', 'Emergency Donor'])].copy()
    donors['churn'] = (donors['user_donation_active_status'].str.strip().str.lower() == 'inactive').astype(int)

    X = donors[FEATURE_COLS].copy()
    # Replace empty strings with NaN for numerics
    for col in NUM_FEATURES:
        X[col] = pd.to_numeric(X[col], errors='coerce')

    y = donors['churn']

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    num_pipe = Pipeline([
        ('impute', SimpleImputer(strategy='median')),
    ])
    cat_pipe = Pipeline([
        ('impute', SimpleImputer(strategy='constant', fill_value='unknown')),
        ('ohe', OneHotEncoder(handle_unknown='ignore', sparse_output=False)),
    ])
    ct = ColumnTransformer([
        ('num', num_pipe, NUM_FEATURES),
        ('cat', cat_pipe, CAT_FEATURES),
    ])

    model = Pipeline([
        ('prep', ct),
        ('clf', LogisticRegression(class_weight='balanced', max_iter=1000, random_state=42)),
    ])

    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test)[:, 1]

    auc_score = roc_auc_score(y_test, y_prob)
    report = classification_report(y_test, y_pred, output_dict=True)
    cm = confusion_matrix(y_test, y_pred).tolist()

    print(f"\n=== Churn Model Metrics ===")
    print(f"AUC: {auc_score:.4f}")
    print(f"Precision (inactive): {report.get('1', {}).get('precision', 0):.3f}")
    print(f"Recall    (inactive): {report.get('1', {}).get('recall', 0):.3f}")
    print(f"Confusion matrix:\n  TN={cm[0][0]} FP={cm[0][1]}\n  FN={cm[1][0]} TP={cm[1][1]}")
    print(f"Train size: {len(X_train)}  Test size: {len(X_test)}")
    print(f"Churn rate in test: {y_test.mean():.3f}")
    print("===========================\n")

    metrics = {
        'auc': round(auc_score, 4),
        'precision_inactive': round(report.get('1', {}).get('precision', 0), 3),
        'recall_inactive': round(report.get('1', {}).get('recall', 0), 3),
        'confusion_matrix': cm,
        'train_size': len(X_train),
        'test_size': len(X_test),
    }

    with open(os.path.join(ARTIFACTS, 'model.pkl'), 'wb') as f:
        pickle.dump(model, f)

    feature_meta = {
        'num_features': NUM_FEATURES,
        'cat_features': CAT_FEATURES,
        'feature_cols': FEATURE_COLS,
    }
    with open(os.path.join(ARTIFACTS, 'feature_meta.json'), 'w') as f:
        json.dump(feature_meta, f, indent=2)

    with open(os.path.join(ARTIFACTS, 'metrics.json'), 'w') as f:
        json.dump(metrics, f, indent=2)

    print(f"Saved model.pkl, feature_meta.json, metrics.json to {ARTIFACTS}")
    return model, metrics


def _load_model():
    path = os.path.join(ARTIFACTS, 'model.pkl')
    with open(path, 'rb') as f:
        return pickle.load(f)


def score_donor(row: dict) -> tuple:
    """Returns (p_churn: float, top_reasons: list[str])."""
    model = _load_model()
    X = pd.DataFrame([{col: row.get(col, 0) for col in FEATURE_COLS}])
    for col in NUM_FEATURES:
        X[col] = pd.to_numeric(X[col], errors='coerce')

    p_churn = float(model.predict_proba(X)[0, 1])

    reasons = []
    if float(row.get('total_calls_n', 0)) > 8:
        reasons.append('over-contacted')
    if float(row.get('days_since_last_donation', 9999)) > 180:
        reasons.append('long-inactive')
    if float(row.get('calls_to_donations_ratio_n', 0)) > 3:
        reasons.append('high-calls-to-donations')
    if not reasons:
        reasons.append('low-engagement' if p_churn > 0.5 else 'likely-active')

    return p_churn, reasons


if __name__ == '__main__':
    build_model()
