"""
Layer-1 reply classifier: TF-IDF + LogisticRegression.
Trained on seed examples; catches replies that beat regex but are clearly one category.
Saves reply_clf.pkl to artifacts/.
"""
import os
import pickle
import sys

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

ARTIFACTS = os.path.join(os.path.dirname(__file__), '..', 'artifacts')

# Seed training examples (labelled for demo; expand with real logs over time)
TRAIN_DATA = [
    # YES
    ('yes sure available',              'YES'),
    ('haan main aa sakta hoon',         'YES'),
    ('ok will do',                      'YES'),
    ('of course happy to help',         'YES'),
    ('yeah sure count me in',           'YES'),
    ('avunu nenu vastanu',              'YES'),
    ('sari nenu ready',                 'YES'),
    ('i am free this week',             'YES'),
    ('can come friday',                 'YES'),
    ('no problem happy to donate',      'YES'),
    ('theek hai main aaunga',           'YES'),
    # NO
    ('no i cannot',                     'NO'),
    ('nahi abhi nahi ho payega',        'NO'),
    ('sorry not possible',              'NO'),
    ('cant make it this time',          'NO'),
    ('i am not available',             'NO'),
    ('nope not now',                    'NO'),
    ('na bhai impossible',              'NO'),
    ('main nahi aaunga',                'NO'),
    ('not in a position to donate',     'NO'),
    # LATER
    ('maybe next week',                 'LATER'),
    ('can we do this thursday',         'LATER'),
    ('baad mein batata hoon',           'LATER'),
    ('let me check my schedule',        'LATER'),
    ('weekend works for me',            'LATER'),
    ('i will be free after 15th',       'LATER'),
    ('shanivaar ko aa sakta hoon',      'LATER'),
    ('perhaps next month',              'LATER'),
    # STOP
    ('please stop messaging me',        'STOP'),
    ('band karo ye messages',           'STOP'),
    ('remove me from your list',        'STOP'),
    ('do not contact me again',         'STOP'),
    ('unsubscribe',                     'STOP'),
    ('mujhe hatao',                     'STOP'),
    # QUESTION
    ('where do i go to donate',         'QUESTION'),
    ('what time should i come',         'QUESTION'),
    ('kahan jaana hai',                 'QUESTION'),
    ('kab aana hai',                    'QUESTION'),
    ('which hospital',                  'QUESTION'),
    ('what do i need to bring',         'QUESTION'),
    # UNCLEAR
    ('hmm',                             'UNCLEAR'),
    ('ok fine whatever',                'UNCLEAR'),
    ('see you later alligator',         'UNCLEAR'),
    ('thik hai dekhte hain',            'UNCLEAR'),
    ('maybe yes maybe no',              'UNCLEAR'),
]

X_train = [t[0] for t in TRAIN_DATA]
y_train = [t[1] for t in TRAIN_DATA]


def train() -> Pipeline:
    # C=20 (light regularisation): with only ~40 seed rows, C=1.0 produced diffuse
    # probabilities (max ~0.2) that could never cross the cascade threshold, leaving
    # L1 effectively dead. Higher C sharpens confidence on clear cases (~0.6-0.8)
    # while gibberish stays low (~0.2), so L1 fires on the easy ones and defers the
    # rest to L2. Expand TRAIN_DATA with real logs to raise this confidence further.
    clf = Pipeline([
        ('tfidf', TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)),
        ('lr',    LogisticRegression(max_iter=1000, C=20.0, class_weight='balanced')),
    ])
    clf.fit(X_train, y_train)
    return clf


def save(clf: Pipeline) -> str:
    os.makedirs(ARTIFACTS, exist_ok=True)
    path = os.path.join(ARTIFACTS, 'reply_clf.pkl')
    with open(path, 'wb') as f:
        pickle.dump(clf, f)
    return path


if __name__ == '__main__':
    clf = train()
    path = save(clf)
    print(f'reply_clf.pkl saved to {path}')
    # Quick sanity check
    tests = [
        ('haan main ready hoon', 'YES'),
        ('stop bothering me', 'STOP'),
        ('next saturday maybe', 'LATER'),
        ('nahi sorry', 'NO'),
    ]
    for text, expected in tests:
        pred = clf.predict([text])[0]
        prob = clf.predict_proba([text]).max()
        ok = '✓' if pred == expected else '✗'
        print(f'  {ok} "{text}" → {pred} ({prob:.2f}) [expected {expected}]')
