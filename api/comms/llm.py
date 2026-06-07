"""
LLM wrapper using LangChain structured output.
LLM_BACKEND=mock    → MockLLM, $0, deterministic — use for all dev/local testing.
LLM_BACKEND=bedrock → Nova Micro (classify) + Claude Haiku (translate/soften).
LLM_BACKEND=grok    → xAI Grok via OpenAI-compatible REST. (Aliases: groq, xai, openai)

All payloads MUST be redacted before calling. Result-cached in store.
"""
import hashlib
import os
import re as _re
from datetime import date as _date, timedelta as _timedelta
from typing import Optional

from pydantic import BaseModel, Field

LLM_BACKEND       = os.environ.get('LLM_BACKEND', 'mock')
CLASSIFY_MODEL_ID = os.environ.get('CLASSIFY_MODEL_ID', 'us.amazon.nova-micro-v1:0')
GEN_MODEL_ID      = os.environ.get('GEN_MODEL_ID', 'us.anthropic.claude-haiku-4-5-20251001-v1:0')
BEDROCK_REGION    = os.environ.get('BEDROCK_REGION', 'us-east-1')
DAILY_CAP         = int(os.environ.get('LLM_DAILY_CALL_CAP', '200'))

# OpenAI-compatible backend config
_OPENAI_BACKENDS = {'grok', 'groq', 'xai', 'openai'}
GROK_API_KEY = (os.environ.get('GROK_API_KEY') or os.environ.get('GROQ_API_KEY')
                or os.environ.get('Grok_API')  or os.environ.get('OPENAI_API_KEY', ''))
_is_groq = GROK_API_KEY.startswith('gsk_') if GROK_API_KEY else False
_DEFAULT_BASE  = 'https://api.groq.com/openai/v1' if _is_groq else 'https://api.x.ai/v1'
_DEFAULT_MODEL = 'llama-3.3-70b-versatile'        if _is_groq else 'grok-2-1212'

GROK_BASE_URL = os.environ.get('GROK_BASE_URL', _DEFAULT_BASE)
GROK_MODEL    = os.environ.get('GROK_MODEL', _DEFAULT_MODEL)
GROK_PRICE_IN  = float(os.environ.get('GROK_PRICE_IN', '0.0006'))
GROK_PRICE_OUT = float(os.environ.get('GROK_PRICE_OUT', '0.0008'))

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


# --- LangChain Pydantic Schema ---
class ReplyClassification(BaseModel):
    intent: str = Field(description="One of: YES, NO, LATER, STOP, QUESTION, UNCLEAR")
    confidence: float = Field(description="Confidence score between 0.0 and 1.0")
    avail_date: Optional[str] = Field(default=None, description="ISO-8601 date (YYYY-MM-DD) when they can donate. Resolve relative dates to an actual date.")
    defer_reason: Optional[str] = Field(default=None, description="Short slug e.g. fever, medication, tattoo, recent_donation, pregnancy, surgery, illness, low_hb, other")
    defer_days: Optional[int] = Field(default=None, description="Number of days until eligible again")
    question_topic: Optional[str] = Field(default=None, description="Short slug if intent=QUESTION e.g. location, timing, process, eligibility")


def _get_llm(model_type='classify'):
    """Returns a LangChain Chat Model configured for structured output."""
    if LLM_BACKEND in _OPENAI_BACKENDS:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=GROK_MODEL,
            api_key=GROK_API_KEY,
            base_url=GROK_BASE_URL,
            temperature=0 if model_type == 'classify' else 0.3
        )
    else:
        # Default Bedrock
        from langchain_aws import ChatBedrockConverse
        model_id = CLASSIFY_MODEL_ID if model_type == 'classify' else GEN_MODEL_ID
        return ChatBedrockConverse(
            model_id=model_id,
            region_name=BEDROCK_REGION,
            temperature=0 if model_type == 'classify' else 0.3
        )


_TODAY_PLUS = _re.compile(r'<today\+(\d+)>')

def _sanitise_avail_date(value) -> str | None:
    if not value or not isinstance(value, str):
        return None
    m = _TODAY_PLUS.search(value)
    if m:
        return (_date.today() + _timedelta(days=int(m.group(1)))).isoformat()
    if _re.match(r'^\d{4}-\d{2}-\d{2}$', value.strip()):
        return value.strip()
    return None

def _key(text: str, call_type: str) -> str:
    return hashlib.sha256(f'{call_type}:{text}'.encode()).hexdigest()[:32]


def classify(safe_text: str, store, need_id: str = None) -> dict:
    """Classify a redacted donor reply into one of INTENTS using LangChain."""
    key = _key(safe_text, 'classify')
    cached = store.cache_get(key)
    if cached:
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

    from langchain_core.prompts import PromptTemplate
    system_prompt = PromptTemplate.from_template(
        "You are a structured data extractor for a blood donation coordination system.\n"
        "The donor reply has already had all PII redacted. Your job is to classify and extract structured slots from it.\n\n"
        "Input text: {text}\n\n"
        "Extract the intent, confidence, and relevant slots based on the text."
    )

    try:
        llm = _get_llm('classify')
        structured_llm = llm.with_structured_output(ReplyClassification)
        chain = system_prompt | structured_llm
        
        parsed = chain.invoke({"text": safe_text})

        # Process cost (rough estimate if token counts aren't easily exposed by chain)
        # LangChain's AIMessage captures usage metadata, but with_structured_output hides it.
        # We will use a standard estimate or try to grab it from callbacks, but for brevity:
        in_t = len(safe_text) // 4 + 100
        out_t = 50
        
        price_in, price_out = _PRICE['classify']['in'], _PRICE['classify']['out']
        if LLM_BACKEND in _OPENAI_BACKENDS:
            price_in, price_out = GROK_PRICE_IN, GROK_PRICE_OUT
            model_name = GROK_MODEL
        else:
            model_name = CLASSIFY_MODEL_ID
            
        cost = (in_t * price_in + out_t * price_out) / 1000

        intent = parsed.intent if parsed.intent in INTENTS else 'UNCLEAR'
        slots = {}
        if parsed.defer_reason: slots['defer_reason'] = parsed.defer_reason
        if parsed.defer_days: slots['defer_days'] = parsed.defer_days
        if parsed.question_topic: slots['question_topic'] = parsed.question_topic
        
        clean_date = _sanitise_avail_date(parsed.avail_date)
        if clean_date:
            slots['avail_date'] = clean_date

        result = {
            'intent':     intent,
            'confidence': float(parsed.confidence),
            'slots':      slots,
            'llm_used':   True,
            'cost_usd':   cost,
        }
        
        store.cache_set(key, result)
        store.log_cost(need_id, model_name, 'classify', in_t, out_t, cost)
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

    from langchain_core.messages import SystemMessage, HumanMessage
    
    system = SystemMessage(content=f'Translate this blood donation outreach message to {target_lang}. Keep it warm, brief, and respectful. Reply with only the translated text.')
    human = HumanMessage(content=text)

    try:
        llm = _get_llm('translate')
        resp = llm.invoke([system, human])
        translated = resp.content.strip()

        # Rough token estimation
        in_t = len(text) // 4 + 50
        out_t = len(translated) // 4 + 10
        
        price_in, price_out = _PRICE['translate']['in'], _PRICE['translate']['out']
        if LLM_BACKEND in _OPENAI_BACKENDS:
            price_in, price_out = GROK_PRICE_IN, GROK_PRICE_OUT
            model_name = GROK_MODEL
        else:
            model_name = GEN_MODEL_ID
            
        cost = (in_t * price_in + out_t * price_out) / 1000

        store.cache_set(key, {'text': translated})
        store.log_cost(need_id, model_name, 'translate', in_t, out_t, cost)
        return translated
    except Exception:
        return text
