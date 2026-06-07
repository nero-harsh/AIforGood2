"""
4-layer reply parsing cascade.
L0: regex/keyword + libraries  ($0, ~70-80%)
L1: TF-IDF + LogReg classifier ($0, ~+15%)
L2: Groq/Bedrock LLM           (redacted, cached, ~5%)
L3: volunteer triage            ($0)

OPT-OUT fail-safe runs before everything else — never misses a withdrawal.
"""
import os
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

# 0.55: realistic for the small seed-trained L1 model — fires on confident replies,
# defers uncertain ones to L2. Raise once TRAIN_DATA grows with real logs.
CLF_THRESHOLD = float(os.environ.get('CLF_THRESHOLD', '0.55'))
THETA         = float(os.environ.get('THETA', '0.70'))

# ── Multilingual intent lexicons ───────────────────────────────────────────────
_YES  = re.compile(
    r'\b(yes|haan|ha\b|ok|okay|sari|avunu|bolega|sure|will do|ready|available|'
    r'karutha|tama|aw\b|done|theek hai|zaroor|bilkul)\b', re.I)
# "available in/after/within/next …" signals a future time → LATER, not YES
_AVAIL_LATER = re.compile(r'\bavailable\s+(?:in|after|within|next)\b', re.I)
# Negation words that flip an apparent YES into something L1/L2 must judge.
# e.g. "yes, I will not come" / "ok but won't be able to" / "sure but cannot"
_NEGATION = re.compile(
    r"\b(not|won'?t|will not|cannot|can'?t|wont|no longer|never|nahi|nai)\b", re.I
)
_NO   = re.compile(
    r'\b(no\b|nahi|nai|nope|cannot|cant|won\'t|na\b|vaddhu|illu|sorry|no thanks|'
    r'nako|naa\b|impossible)\b', re.I)
_LATER = re.compile(
    r'\b(later|baad mein|kal\b|agle|next week|thursday|friday|saturday|weekend|'
    r'after\b|when i|let me|maybe|shanivaar|ravivaar)\b', re.I)
_STOP = re.compile(
    r'\b(stop|band karo|opt.?out|remove me|unsubscribe|do not contact|'
    r"don'?t contact|no more|rokh|hatao)\b", re.I)
_QUESTION = re.compile(r'[?]|\b(kya|what|where|when|how|kaisa|kahan|kab|kyun)\b', re.I)

# ── Eligibility-deferral gazetteer ─────────────────────────────────────────────
_DEFER = [
    (re.compile(r'\b(fever|bukhar|sick|unwell|ill\b|flu)\b', re.I),              7,   'fever'),
    (re.compile(r'\b(antibiotic|medicine|tablet|dawa)\b', re.I),                 14,  'medication'),
    (re.compile(r'\b(tattoo|piercing)\b', re.I),                                  180, 'tattoo'),
    (re.compile(r'\b(donated|donate last|just donated|recently donat)\b', re.I), 90,  'recent_donation'),
    (re.compile(r'\b(pregnant|pregnancy|garbh)\b', re.I),                        365, 'pregnancy'),
    (re.compile(r'\b(surgery|operation)\b', re.I),                               180, 'surgery'),
    (re.compile(r'\b(malaria|dengue|typhoid)\b', re.I),                          90,  'illness'),
    (re.compile(r'\b(low hb|anaemia|anemia|haemoglobin)\b', re.I),               30,  'low_hb'),
]

_clf = None  # Layer-1 classifier, lazy-loaded


def _load_clf():
    global _clf
    if _clf is not None:
        return _clf
    try:
        import pickle, os as _os
        path = _os.path.join(_os.path.dirname(__file__), '..', '..', 'artifacts', 'reply_clf.pkl')
        if _os.path.exists(path):
            with open(path, 'rb') as f:
                _clf = pickle.load(f)
    except Exception:
        pass
    return _clf


@dataclass
class ParseResult:
    intent: str
    slots: dict = field(default_factory=dict)
    confidence: float = 1.0
    llm_used: bool = False
    layer: int = 0


def _norm(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r'[^\w\s?]', ' ', text)
    return re.sub(r'\s+', ' ', text)


# ── Relative-span date resolver ────────────────────────────────────────────────
# Patterns: "after 6 months", "in 3 weeks", "next year", "in 2 days", etc.
_REL_PATTERNS = [
    # explicit number + unit
    (re.compile(r'\b(?:after|in|within)\s+(\d+)\s+year',   re.I), lambda n: int(n) * 365),
    (re.compile(r'\b(?:after|in|within)\s+(\d+)\s+month',  re.I), lambda n: int(n) * 30),
    (re.compile(r'\b(?:after|in|within)\s+(\d+)\s+week',   re.I), lambda n: int(n) * 7),
    (re.compile(r'\b(?:after|in|within)\s+(\d+)\s+day',    re.I), lambda n: int(n)),
    # "a month" / "a year" (no number)
    (re.compile(r'\b(?:after|in)\s+a\s+year\b',            re.I), lambda _: 365),
    (re.compile(r'\b(?:after|in)\s+a\s+month\b',           re.I), lambda _: 30),
    (re.compile(r'\b(?:after|in)\s+a\s+week\b',            re.I), lambda _: 7),
    # "next year / next month"
    (re.compile(r'\bnext\s+year\b',                         re.I), lambda _: 365),
    (re.compile(r'\bnext\s+month\b',                        re.I), lambda _: 30),
    # Hindi/Hinglish relative spans
    (re.compile(r'\b(\d+)\s+mahine\b',                      re.I), lambda n: int(n) * 30),
    (re.compile(r'\b(\d+)\s+hafte\b',                       re.I), lambda n: int(n) * 7),
    (re.compile(r'\bagle\s+saal\b',                         re.I), lambda _: 365),
    (re.compile(r'\bagle\s+mahine\b',                       re.I), lambda _: 30),
]


def _resolve_date(raw_text: str) -> Optional[str]:
    """
    Resolve any date expression in raw_text to an ISO-8601 date string.
    Tries relative-span patterns first (no external lib), then dateutil fuzzy parse.
    Returns None if nothing found.
    """
    today = date.today()

    for pat, days_fn in _REL_PATTERNS:
        m = pat.search(raw_text)
        if m:
            try:
                groups = m.groups()
                days = days_fn(groups[0] if groups else None)
                return (today + timedelta(days=days)).isoformat()
            except Exception:
                continue

    # Fall back to dateutil for explicit dates ("next Thursday", "15 August", etc.)
    try:
        from dateutil import parser as dp
        d = dp.parse(raw_text, fuzzy=True, default=None)
        if d and d.date() >= today:   # only future dates make sense here
            return d.date().isoformat()
    except Exception:
        pass
    return None


def parse_reply(raw_text: str, donor_id: str, lang: str, store) -> ParseResult:
    text = _norm(raw_text)

    # OPT-OUT fail-safe: always first
    if _STOP.search(text):
        return ParseResult(intent='STOP', confidence=1.0, layer=0)

    # L0 intent
    intent = conf = None
    if _AVAIL_LATER.search(text):       # "available in/after/next X" → LATER, not YES
        intent, conf = 'LATER', 0.90
    elif _YES.search(text) and not _NEGATION.search(text):
        # Only commit YES at L0 if there's no negation in the same message.
        # "yes, I will not come" has both → pass to L1/L2 to judge the nuance.
        intent, conf = 'YES', 0.95
    elif _NO.search(text):
        intent, conf = 'NO', 0.95
    elif _LATER.search(text):
        intent, conf = 'LATER', 0.90
    elif _QUESTION.search(text):
        intent, conf = 'QUESTION', 0.80

    # L0 slots: deferral gazetteer
    slots: dict = {}
    for pat, days, reason in _DEFER:
        if pat.search(text):
            slots['defer_reason'] = reason
            slots['defer_days']   = days
            # Compute avail_date from the deferral window if not already in text
            slots.setdefault('avail_date',
                (date.today() + timedelta(days=days)).isoformat())
            if intent is None:
                intent, conf = 'NO', 0.85
            break

    # Resolve date for any intent that implies a future time
    resolved_date = _resolve_date(raw_text)
    if resolved_date:
        slots['avail_date'] = resolved_date

    if intent and conf and conf >= THETA:
        return ParseResult(intent=intent, slots=slots, confidence=conf, layer=0)

    # L1: local TF-IDF+LR classifier
    clf = _load_clf()
    if clf is not None:
        try:
            proba    = clf.predict_proba([text])[0]
            best_idx = proba.argmax()
            best_p   = proba[best_idx]
            if best_p >= CLF_THRESHOLD:
                clf_intent = clf.classes_[best_idx]
                return ParseResult(intent=clf_intent, slots=slots,
                                   confidence=float(best_p), layer=1)
        except Exception:
            pass

    # L2: LLM (redacted, result-cached) — returns intent + structured slots
    try:
        from api.privacy.redact import redact, assert_no_pii
        from api.comms.llm import classify as llm_classify
        safe, _ = redact(raw_text, donor_id)
        assert_no_pii(safe, donor_id)
        res = llm_classify(safe, store)
        if res.get('intent'):
            # Merge L2 slots on top of L0 slots (L2 may refine avail_date, etc.)
            merged_slots = {**slots, **res.get('slots', {})}
            return ParseResult(
                intent=res['intent'], slots=merged_slots,
                confidence=res.get('confidence', 0.5),
                llm_used=True, layer=2,
            )
    except Exception:
        pass

    # L3: triage
    return ParseResult(intent='UNCLEAR', slots=slots, confidence=0.0, layer=3)
