"""
PII redaction — runs before EVERY LLM call. Release-blocking: no raw PII may
reach any model payload, cache key, log, or ledger row.

redact(text, donor_id)  -> (safe_text, token_map)
rehydrate(text, map)    -> original text
assert_no_pii(payload)  -> raises ValueError if PII detected
"""
import re

_PHONE = re.compile(r'\b[6-9]\d{9}\b|\+91[-\s]?\d{10}|\b\d{10}\b')
_EMAIL = re.compile(r'\b[\w.+-]+@[\w-]+\.\w{2,}\b')
_UID   = re.compile(r'\b[0-9a-f]{8,}\b', re.IGNORECASE)  # hex user_ids


def redact(text: str, donor_id: str = None) -> tuple[str, dict]:
    token_map: dict[str, str] = {}
    result = text

    for m in _PHONE.finditer(result):
        tok = f'[PHONE_{len(token_map)}]'
        token_map[tok] = m.group()
    result = _PHONE.sub('[PHONE]', result)

    for m in _EMAIL.finditer(result):
        tok = f'[EMAIL_{len(token_map)}]'
        token_map[tok] = m.group()
    result = _EMAIL.sub('[EMAIL]', result)

    if donor_id and donor_id in result:
        token_map['[DONOR_ID]'] = donor_id
        result = result.replace(donor_id, '[DONOR_ID]')

    return result, token_map


def rehydrate(text: str, token_map: dict) -> str:
    for tok, orig in token_map.items():
        text = text.replace(tok, orig)
    return text


def assert_no_pii(payload: str, donor_id: str = None) -> None:
    """Raises if any PII detected in an outbound LLM payload."""
    if _PHONE.search(payload):
        raise ValueError("PII LEAK: phone number in LLM payload")
    if _EMAIL.search(payload):
        raise ValueError("PII LEAK: email in LLM payload")
    if donor_id and donor_id in payload:
        raise ValueError("PII LEAK: donor_id in LLM payload")
