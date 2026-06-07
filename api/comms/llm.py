"""
LLM wrapper.
LLM_BACKEND=mock    → MockLLM, $0, deterministic — use for all dev/local testing.
LLM_BACKEND=bedrock → Nova Micro (classify) + Claude Haiku (translate/soften).
LLM_BACKEND=grok    → xAI Grok via OpenAI-compatible REST (classify + translate).
                      Also accepts 'openai'/'xai' as aliases for any OpenAI-style endpoint.

All payloads MUST be redacted before calling. Result-cached in store.
"""
import hashlib
import json
import os
import re as _re
import urllib.request
import urllib.error
from datetime import date as _date, timedelta as _timedelta

LLM_BACKEND       = os.environ.get('LLM_BACKEND', 'mock')
CLASSIFY_MODEL_ID = os.environ.get('CLASSIFY_MODEL_ID', 'us.amazon.nova-micro-v1:0')
GEN_MODEL_ID      = os.environ.get('GEN_MODEL_ID', 'us.anthropic.claude-haiku-4-5-20251001-v1:0')
BEDROCK_REGION    = os.environ.get('BEDROCK_REGION', 'us-east-1')
DAILY_CAP         = int(os.environ.get('LLM_DAILY_CALL_CAP', '200'))

# ── OpenAI-compatible backend config (Groq / xAI Grok / any OpenAI-style endpoint) ──
# Enable with LLM_BACKEND=grok (aliases: groq, xai, openai) + an API key. stdlib only.
# Key is read from several common names so existing .env entries Just Work.
# Provider is auto-detected from the key prefix when base URL / model aren't set:
#   gsk_… → Groq Cloud (api.groq.com)   |   xai-… → xAI Grok (api.x.ai)
_OPENAI_BACKENDS = {'grok', 'groq', 'xai', 'openai'}
GROK_API_KEY = (os.environ.get('GROK_API_KEY') or os.environ.get('GROQ_API_KEY')
                or os.environ.get('Grok_API')  or os.environ.get('OPENAI_API_KEY', ''))

_is_groq = GROK_API_KEY.startswith('gsk_')
_DEFAULT_BASE  = 'https://api.groq.com/openai/v1' if _is_groq else 'https://api.x.ai/v1'
_DEFAULT_MODEL = 'llama-3.3-70b-versatile'        if _is_groq else 'grok-2-1212'

GROK_BASE_URL = os.environ.get('GROK_BASE_URL', _DEFAULT_BASE)
GROK_MODEL    = os.environ.get('GROK_MODEL', _DEFAULT_MODEL)
# USD per 1K tokens — override via env to match your plan. Defaults are conservative.
GROK_PRICE_IN  = float(os.environ.get('GROK_PRICE_IN', '0.0006'))
GROK_PRICE_OUT = float(os.environ.get('GROK_PRICE_OUT', '0.0008'))

# USD per 1K tokens
_PRICE = {
    'classify':  {'in': 0.000035, 'out': 0.000140},   # Nova Micro
    'translate': {'in': 0.000800, 'out': 0.004000},   # Haiku
    'soften':    {'in': 0.000800, 'out': 0.004000},
}

INTENTS = ['YES', 'NO', 'LATER', 'STOP', 'QUESTION', 'UNCLEAR']

_MOCK_KW = {
    'yes': 'YES', 'haan': 'YES', 'ok': 'YES', 'avunu': 'YES', 'sari': 'YES',
    'no': 'NO', 'nahi': 'NO', 'nai': 'NO',
    'later': 'LATER', 'baad': 'LATER', 'thursday': 'LATER', 'tomorrow': 'LATER',
    'stop': 'STOP', 'band': 'STOP', 'opt out': 'STOP',
}

_bedrock = None


def _client():
    global _bedrock
    if _bedrock is None:
        import boto3
        _bedrock = boto3.client('bedrock-runtime', region_name=BEDROCK_REGION)
    return _bedrock


def _openai_chat(system: str, user: str, max_tokens: int, temperature: float) -> dict:
    """
    Call an OpenAI-compatible /chat/completions endpoint (xAI Grok by default).
    Returns {'text': str, 'in_tokens': int, 'out_tokens': int}. Raises on failure
    so callers can fall back gracefully.
    """
    if not GROK_API_KEY:
        raise RuntimeError('GROK_API_KEY (or OPENAI_API_KEY) not set')

    url = GROK_BASE_URL.rstrip('/') + '/chat/completions'
    payload = json.dumps({
        'model': GROK_MODEL,
        'messages': [
            {'role': 'system', 'content': system},
            {'role': 'user',   'content': user},
        ],
        'max_tokens': max_tokens,
        'temperature': temperature,
    }).encode()
    req = urllib.request.Request(url, data=payload, method='POST', headers={
        'Authorization': f'Bearer {GROK_API_KEY}',
        'Content-Type': 'application/json',
        # Groq sits behind Cloudflare, which blocks the default 'Python-urllib'
        # UA with error 1010. A normal UA gets through.
        'User-Agent': 'saarathi/1.0',
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors='replace')[:300]
        raise RuntimeError(f'HTTP {e.code}: {detail}') from None
    text  = body['choices'][0]['message']['content']
    usage = body.get('usage', {}) or {}
    return {
        'text':       text,
        'in_tokens':  usage.get('prompt_tokens', 0),
        'out_tokens': usage.get('completion_tokens', 0),
    }


def _strip_json(text: str) -> str:
    """Extract a JSON object from an LLM reply that may wrap it in ``` fences or prose."""
    t = text.strip()
    if t.startswith('```'):
        t = t.split('```')[1] if '```' in t[3:] else t[3:]
        if t.lstrip().startswith('json'):
            t = t.lstrip()[4:]
    start, end = t.find('{'), t.rfind('}')
    return t[start:end + 1] if start != -1 and end != -1 else t


_TODAY_PLUS = _re.compile(r'<today\+(\d+)>')


def _sanitise_avail_date(value) -> str | None:
    """
    Resolve LLM avail_date to a clean ISO-8601 string.
    Handles:
      - real ISO dates ("2026-12-07")          → returned as-is
      - LLM template echoes ("<today+180>")    → resolved to actual date
      - anything else                          → discarded (None)
    """
    if not value or not isinstance(value, str):
        return None
    m = _TODAY_PLUS.search(value)
    if m:
        return (_date.today() + _timedelta(days=int(m.group(1)))).isoformat()
    # Accept only plausible ISO date strings (YYYY-MM-DD)
    if _re.match(r'^\d{4}-\d{2}-\d{2}$', value.strip()):
        return value.strip()
    return None


def _key(text: str, call_type: str) -> str:
    return hashlib.sha256(f'{call_type}:{text}'.encode()).hexdigest()[:32]


def classify(safe_text: str, store, need_id: str = None) -> dict:
    """Classify a redacted donor reply into one of INTENTS."""
    key = _key(safe_text, 'classify')
    cached = store.cache_get(key)
    if cached:
        # Sanitise avail_date in cached results too (handles stale <today+N> literals)
        if cached.get('slots', {}).get('avail_date'):
            clean = _sanitise_avail_date(cached['slots']['avail_date'])
            if clean:
                cached['slots']['avail_date'] = clean
            else:
                cached['slots'].pop('avail_date', None)
        return {**cached, 'from_cache': True}

    if LLM_BACKEND == 'mock':
        low = safe_text.lower()
        intent = next((v for k, v in _MOCK_KW.items() if k in low), 'UNCLEAR')
        return {'intent': intent, 'confidence': 0.9, 'llm_used': False, 'cost_usd': 0.0}

    if store.get_llm_call_count() >= DAILY_CAP:
        return {'intent': 'UNCLEAR', 'confidence': 0.0, 'llm_used': False,
                'cost_usd': 0.0, 'error': 'daily_cap_reached'}

    system = (
        "You are a structured data extractor for a blood donation coordination system.\n"
        "The donor reply has already had all PII redacted. Your job is to classify and "
        "extract structured slots from it.\n\n"
        "Return ONLY a JSON object with these fields (omit fields that don't apply):\n"
        "{\n"
        '  "intent": one of YES | NO | LATER | STOP | QUESTION | UNCLEAR,\n'
        '  "confidence": 0.0-1.0,\n'
        '  "avail_date": "YYYY-MM-DD" (when they can donate — resolve relative expressions '
        'like "next year", "after 6 months", "in 3 weeks" to an actual date from today),\n'
        '  "defer_reason": short slug e.g. fever | medication | tattoo | recent_donation | '
        'pregnancy | surgery | illness | low_hb | other,\n'
        '  "defer_days": integer (how many days until eligible again),\n'
        '  "question_topic": short slug if intent=QUESTION e.g. location | timing | process | eligibility\n'
        "}\n\n"
        "Examples (dates are illustrative ISO-8601; compute the real date from today):\n"
        '  "I will donate after 6 months" → {"intent":"LATER","confidence":0.97,"avail_date":"2026-12-07","defer_days":180}\n'
        '  "Had dengue, will be fine in 3 months" → {"intent":"NO","confidence":0.95,"defer_reason":"illness","defer_days":90,"avail_date":"2026-09-07"}\n'
        '  "Next week aa sakta hoon" → {"intent":"LATER","confidence":0.93,"avail_date":"2026-06-14"}\n'
        '  "Where do I go?" → {"intent":"QUESTION","confidence":0.98,"question_topic":"location"}\n'
        "Reply with ONLY the JSON object, no explanation."
    )

    def _parse_llm_result(parsed: dict, in_t: int, out_t: int,
                          price_in: float, price_out: float) -> dict:
        intent = parsed.get('intent', 'UNCLEAR')
        if intent not in INTENTS:
            intent = 'UNCLEAR'
        slots: dict = {}
        for k in ('defer_reason', 'defer_days', 'question_topic'):
            if parsed.get(k) is not None:
                slots[k] = parsed[k]
        clean_date = _sanitise_avail_date(parsed.get('avail_date'))
        if clean_date:
            slots['avail_date'] = clean_date
        cost = (in_t * price_in + out_t * price_out) / 1000
        return {
            'intent':     intent,
            'confidence': float(parsed.get('confidence', 0.5)),
            'slots':      slots,
            'llm_used':   True,
            'cost_usd':   cost,
        }

    # ── OpenAI-compatible (Grok / xAI / Groq) ───────────────────────────────────
    if LLM_BACKEND in _OPENAI_BACKENDS:
        try:
            out    = _openai_chat(system, safe_text, max_tokens=150, temperature=0)
            parsed = json.loads(_strip_json(out['text']))
            result = _parse_llm_result(parsed, out['in_tokens'], out['out_tokens'],
                                        GROK_PRICE_IN, GROK_PRICE_OUT)
            store.cache_set(key, result)
            store.log_cost(need_id, GROK_MODEL, 'classify',
                           out['in_tokens'], out['out_tokens'], result['cost_usd'])
            return result
        except Exception as e:
            return {'intent': 'UNCLEAR', 'confidence': 0.0, 'slots': {}, 'llm_used': False,
                    'cost_usd': 0.0, 'error': f'grok: {e}'}

    # ── AWS Bedrock ──────────────────────────────────────────────────────────────
    try:
        resp = _client().converse(
            modelId=CLASSIFY_MODEL_ID,
            system=[{'text': system}],
            messages=[{'role': 'user', 'content': [{'text': safe_text}]}],
            inferenceConfig={'maxTokens': 150, 'temperature': 0},
        )
        raw    = resp['output']['message']['content'][0]['text']
        parsed = json.loads(_strip_json(raw))
        usage  = resp.get('usage', {})
        in_t, out_t = usage.get('inputTokens', 0), usage.get('outputTokens', 0)
        result = _parse_llm_result(parsed, in_t, out_t,
                                    _PRICE['classify']['in'], _PRICE['classify']['out'])
        store.cache_set(key, result)
        store.log_cost(need_id, CLASSIFY_MODEL_ID, 'classify', in_t, out_t, result['cost_usd'])
        return result
    except Exception as e:
        return {'intent': 'UNCLEAR', 'confidence': 0.0, 'slots': {}, 'llm_used': False,
                'cost_usd': 0.0, 'error': str(e)}


def translate(text: str, target_lang: str, store, need_id: str = None) -> str:
    """Translate/soften an outbound message. Returns original if mock or en."""
    if LLM_BACKEND == 'mock' or target_lang in ('en', 'english', ''):
        return text

    key = _key(f'{target_lang}:{text}', 'translate')
    cached = store.cache_get(key)
    if cached:
        return cached.get('text', text)

    system = (
        f'Translate this blood donation outreach message to {target_lang}. '
        'Keep it warm, brief, and respectful. Reply with only the translated text.'
    )

    # ── OpenAI-compatible (Grok / xAI) ──────────────────────────────────────────
    if LLM_BACKEND in _OPENAI_BACKENDS:
        try:
            out = _openai_chat(system, text, max_tokens=200, temperature=0.3)
            translated = out['text'].strip()
            in_t, out_t = out['in_tokens'], out['out_tokens']
            cost = (in_t * GROK_PRICE_IN + out_t * GROK_PRICE_OUT) / 1000
            store.cache_set(key, {'text': translated})
            store.log_cost(need_id, GROK_MODEL, 'translate', in_t, out_t, cost)
            return translated
        except Exception:
            return text

    try:
        resp = _client().converse(
            modelId=GEN_MODEL_ID,
            system=[{'text': system}],
            messages=[{'role': 'user', 'content': [{'text': text}]}],
            inferenceConfig={'maxTokens': 200, 'temperature': 0.3},
        )
        translated = resp['output']['message']['content'][0]['text']
        usage = resp.get('usage', {})
        in_t, out_t = usage.get('inputTokens', 0), usage.get('outputTokens', 0)
        cost = (in_t * _PRICE['translate']['in'] + out_t * _PRICE['translate']['out']) / 1000
        store.cache_set(key, {'text': translated})
        store.log_cost(need_id, GEN_MODEL_ID, 'translate', in_t, out_t, cost)
        return translated
    except Exception:
        return text
