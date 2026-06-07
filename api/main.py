"""
Saarathi FastAPI app — all routes.
Local: uvicorn api.main:app --reload --port 8000
AWS Lambda: handler = Mangum(app)
"""
import json
import os
import sys
from datetime import datetime
from urllib.parse import parse_qs

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ml.pipeline import load_clean
from api.store import get_store
from api.forecast import forecast_all, bridge_health
from api.matching import rank_donors
from api.orchestrator.states import Trigger, STATE_LABELS
from api.orchestrator.engine import advance
from api.orchestrator.scheduler import create_due_needs, trigger_retention_nudges
from api.ledger.cost import get_ledger

# ── Startup state ─────────────────────────────────────────────────────────────
_df    = None
_store = None


def _get_df():
    global _df
    if _df is None:
        _df = load_clean()
    return _df


def _get_store():
    global _store
    if _store is None:
        _store = get_store()
    return _store


import logging as _logging

# Suppress uvicorn access logs for high-frequency dashboard poll endpoints
# (/stats, /needs, /ledger). They fire every ~30s from the UI and spam the
# terminal; real action endpoints (POST /needs/*, /sim/day) still log normally.
_uvicorn_access = _logging.getLogger('uvicorn.access')
_original_filter = None

class _SuppressPollFilter(_logging.Filter):
    _QUIET = {'/stats', '/needs', '/ledger'}
    def filter(self, record):
        msg = record.getMessage()
        return not any(f'"{p} ' in msg or f'"{p}"' in msg for p in self._QUIET)

_uvicorn_access.addFilter(_SuppressPollFilter())

app = FastAPI(title='Saarathi API', version='1.0')


@app.middleware('http')
async def _strip_api_prefix(request: Request, call_next):
    """The built frontend prefixes API calls with /api (matching the Vite dev
    proxy). In production there is no proxy, so strip the prefix here and let the
    request hit the root-mounted routes instead of the SPA catch-all."""
    path = request.scope.get('path', '')
    if path == '/api' or path.startswith('/api/'):
        new_path = path[4:] or '/'
        request.scope['path'] = new_path
        request.scope['raw_path'] = new_path.encode()
    return await call_next(request)


@app.on_event('startup')
def _seed_consent_on_live():
    """Grant consent for all bridge donors when running in live channel mode.
    In sim mode consent is unknown→allowed; in live mode unknown→blocked,
    so we pre-grant for the demo dataset on startup."""
    if os.environ.get('CHANNEL_BACKEND', 'sim') != 'live':
        return
    try:
        df    = _get_df()
        store = _get_store()
        donors = df[df['role'].isin(['Bridge Donor', 'Emergency Donor'])]
        for uid in donors['user_id'].dropna().unique():
            if store.get_consent(str(uid)) != 'revoked':
                store.set_consent(str(uid), 'granted')
        print(f'[startup] consent granted for {len(donors["user_id"].dropna().unique())} donors (live mode)')
    except Exception as exc:
        print(f'[startup] consent seed failed: {exc}')


app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:5173', 'http://localhost:3000', '*'],
    allow_methods=['*'],
    allow_headers=['*'],
)


# ── Request models ────────────────────────────────────────────────────────────

class ReplyBody(BaseModel):
    text: str
    lang: str = 'en'
    channel: str = 'sim'


class EditBody(BaseModel):
    message: str = ''


class TriageResolveBody(BaseModel):
    intent: str = 'YES'
    avail_date: str = ''


class AutonomyBody(BaseModel):
    mode: str  # auto | approve | manual


# ── Bridge / forecast endpoints (carried over) ────────────────────────────────

@app.get('/bridges')
def get_bridges():
    return forecast_all(_get_df(), _get_store())


@app.get('/forecast/{bridge_id}')
def get_forecast(bridge_id: str):
    result = bridge_health(bridge_id, _get_df(), _get_store())
    if result.get('error'):
        raise HTTPException(404, result['error'])
    return result


@app.get('/match/{bridge_id}')
def get_match(bridge_id: str, top_n: int = 5):
    df = _get_df()
    roster = df[df['bridge_id'] == bridge_id]
    if roster.empty:
        raise HTTPException(404, f'Bridge {bridge_id} not found')
    bgs = roster['bridge_blood_group'].dropna()
    bgs = bgs[bgs != '']
    bridge_bg = bgs.iloc[0] if not bgs.empty else None
    donors = rank_donors(bridge_id, df, _get_store(), top_n=top_n, bridge_bg=bridge_bg)
    return {'bridge_id': bridge_id, 'bridge_blood_group': bridge_bg, 'matched': donors}


def _enrich_need(need: dict) -> dict:
    if not need:
        return need
    st = need.get('state')
    need['state_label'] = STATE_LABELS.get(st, st)
    # Extract the timestamp when the donor responded (transition to REPLY_PARSED)
    resp_ev = next((ev for ev in need.get('history', []) if ev.get('to') == 'REPLY_PARSED'), None)
    if resp_ev:
        need['responded_at'] = resp_ev['ts']
    return need


# ── Needs board ───────────────────────────────────────────────────────────────

@app.get('/needs')
def list_needs(state: str = None):
    store = _get_store()
    needs = store.list_needs(state=state)
    return [_enrich_need(n) for n in needs]


@app.get('/triage')
def list_triage():
    store = _get_store()
    needs = store.list_needs(state='NEEDS_TRIAGE')
    return [_enrich_need(n) for n in needs]


@app.get('/needs/{need_id}')
def get_need(need_id: str):
    need = _get_store().get_need(need_id)
    if need is None:
        raise HTTPException(404, f'Need {need_id} not found')
    need = _enrich_need(need)
    need['messages'] = _get_store().list_messages(need_id)
    return need


# ── Scheduler: raise needs for due bridges ────────────────────────────────────

@app.post('/needs/raise')
def raise_needs():
    store = _get_store()
    df    = _get_df()
    from api.sim import seed_centers
    seed_centers(store)
    created = create_due_needs(df, store)
    nudges = trigger_retention_nudges(df, store)
    return {'created': created, 'count': len(created)}


# ── Need lifecycle actions ────────────────────────────────────────────────────

def _execute_actions(actions: list) -> None:
    """Execute side-effect actions returned by the engine (send WhatsApp, email, etc.)."""
    from api.comms.channel import get_channel, CHANNEL_BACKEND
    print(f'[execute_actions] {len(actions)} action(s), CHANNEL_BACKEND={CHANNEL_BACKEND}')
    for action in actions:
        atype = action.get('type')
        print(f'[execute_actions] → {atype}')
        try:
            if atype == 'SendMessage':
                ch   = get_channel('whatsapp')
                text = ch.render(action.get('template', ''), action.get('slots', {}))
                print(f'[execute_actions] sending via {ch.__class__.__name__}: "{text[:60]}..."')
                ch.send(to=action.get('to', ''), text=text)
            elif atype == 'NotifyBank':
                ch   = get_channel('email')
                text = ch.render('bank_notify', {
                    'blood_group': action.get('blood_group', ''),
                    'need_id':     action.get('need_id', ''),
                    'date':        'next available slot',
                })
                ch.send(to='blood-bank@demo.local', text=text)
        except Exception as exc:
            print(f'[execute_actions] {atype} FAILED: {exc}')


def _advance(need_id: str, trigger: str, payload: dict = None):
    store = _get_store()
    df    = _get_df()
    try:
        state, actions = advance(need_id, trigger, payload or {}, df, store)
        _execute_actions(actions)
        need = store.get_need(need_id)
        return {'need_id': need_id, 'state': state, 'actions': actions, 'need': _enrich_need(need)}
    except ValueError as e:
        raise HTTPException(404, str(e))
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post('/needs/{need_id}/init')
def init_need(need_id: str):
    return _advance(need_id, Trigger.INIT)


@app.post('/needs/{need_id}/approve')
def approve_need(need_id: str):
    return _advance(need_id, Trigger.APPROVE)


@app.post('/needs/{need_id}/skip')
def skip_need(need_id: str):
    return _advance(need_id, Trigger.SKIP)


@app.post('/needs/{need_id}/edit')
def edit_need(need_id: str, body: EditBody):
    return _advance(need_id, Trigger.EDIT, {'message': body.message})


@app.post('/needs/{need_id}/takeover')
def takeover_need(need_id: str):
    return _advance(need_id, Trigger.TAKEOVER)


@app.post('/needs/{need_id}/reply')
def inject_reply(need_id: str, body: ReplyBody):
    return _advance(need_id, Trigger.REPLY, body.dict())


@app.post('/needs/{need_id}/timeout')
def reply_timeout(need_id: str):
    return _advance(need_id, Trigger.TIMEOUT)


@app.post('/needs/{need_id}/bank-confirm')
def bank_confirm(need_id: str):
    return _advance(need_id, Trigger.BANK_CONFIRM)


@app.post('/needs/{need_id}/bank-reject')
def bank_reject(need_id: str):
    return _advance(need_id, Trigger.BANK_REJECT)


@app.post('/needs/{need_id}/triage-resolve')
def triage_resolve(need_id: str, body: TriageResolveBody):
    return _advance(need_id, Trigger.TRIAGE_RESOLVE,
                    {'intent': body.intent, 'avail_date': body.avail_date})


@app.put('/needs/{need_id}/autonomy')
def set_autonomy(need_id: str, body: AutonomyBody):
    store = _get_store()
    need  = store.get_need(need_id)
    if need is None:
        raise HTTPException(404)
    if body.mode not in ('auto', 'approve', 'manual'):
        raise HTTPException(400, 'mode must be auto|approve|manual')
    need['autonomy_mode'] = body.mode
    store.save_need(need)
    return {'need_id': need_id, 'autonomy_mode': body.mode}


# ── Donor profiles (auto-populated from chat) ────────────────────────────────

@app.get('/donor-profiles')
def list_donor_profiles():
    """All donors merged from the ML dataset and dynamic DB profile."""
    df = _get_df()
    store = _get_store()
    
    donors_df = df[df['role'].isin(['Bridge Donor', 'Emergency Donor'])]
    dynamic_profiles = {p['donor_id']: p for p in store.list_donor_profiles()}
    
    results = []
    for _, row in donors_df.iterrows():
        uid = str(row.get('user_id', ''))
        if not uid: continue
        
        dyn = dynamic_profiles.get(uid, {})
        p_churn, _ = store.get_churn(uid)
        
        next_date = dyn.get('next_donation_date') or row.get('next_eligible_date_dt')
        if hasattr(next_date, 'isoformat'):
            next_date = next_date.isoformat()
            
        is_eligible = False
        if next_date:
            try:
                if isinstance(next_date, str):
                    nd = datetime.fromisoformat(next_date)
                else:
                    nd = next_date
                is_eligible = nd <= datetime.utcnow()
            except:
                pass
                
        results.append({
            'donor_id': uid,
            'phone': f"Donor {uid[:6]}",  # Masked phone for demo
            'blood_group': row.get('blood_group', 'Unknown'),
            'p_churn': p_churn,
            'is_eligible': is_eligible,
            'last_donation_date': dyn.get('last_donation_date') or str(row.get('last_donation_date', '')),
            'next_eligible_date': next_date,
            'defer_reason': dyn.get('defer_reason'),
            'total_donations': dyn.get('total_donations') or int(row.get('total_donations', 0)),
        })
    return results


@app.get('/donor-profiles/{donor_id}')
def get_donor_profile(donor_id: str):
    p = _get_store().get_donor_profile(donor_id)
    if not p:
        raise HTTPException(404, 'No profile for this donor yet')
    return p


# ── Simulate day ──────────────────────────────────────────────────────────────

@app.post('/sim/day')
def simulate_day():
    from api.sim import run_simulate_day
    return run_simulate_day(_get_store(), _get_df())


# ── Ledger / cost ─────────────────────────────────────────────────────────────

@app.get('/ledger')
def ledger():
    return get_ledger(_get_store())


# ── Audit ─────────────────────────────────────────────────────────────────────

@app.get('/audit')
def audit(need_id: str = None, limit: int = 50):
    return _get_store().get_audit(need_id=need_id, limit=limit)


# ── Stats (dashboard strip) ───────────────────────────────────────────────────

@app.get('/stats')
def stats():
    df     = _get_df()
    store  = _get_store()
    needs  = store.list_needs()
    counts = {'NEED_RAISED': 0, 'AWAITING_APPROVAL': 0, 'DONOR_ASKED': 0,
              'NEEDS_TRIAGE': 0, 'CLOSED_LOGGED': 0, 'FAILED': 0}
    for n in needs:
        st = n.get('state')
        if not st:
            continue  # defensive: never let one malformed/racing row 500 the dashboard
        counts[st] = counts.get(st, 0) + 1

    forecasts  = forecast_all(df, store)
    tier_counts = {'critical': 0, 'watch': 0, 'safe': 0}
    for f in forecasts:
        t = f.get('tier', 'safe')
        tier_counts[t] = tier_counts.get(t, 0) + 1

    total_msgs = store.get_message_count()
    llm_msgs   = store.get_llm_message_count()
    pct_no_llm = round((1 - llm_msgs / max(total_msgs, 1)) * 100, 1)

    return {
        'total_donors':   int(df['role'].isin(['Bridge Donor', 'Emergency Donor']).sum()),
        'total_bridges':  int(len(forecasts)),
        'tier_counts':    tier_counts,
        'needs_counts':   counts,
        'active_needs':   len([n for n in needs if n.get('state') not in ('CLOSED_LOGGED', 'FAILED')]),
        'triage_count':   counts.get('NEEDS_TRIAGE', 0),
        'pct_no_llm':     min(pct_no_llm, 99.9),
        'ai_cost_usd':    round(store.get_cost_total(), 4),
        'llm_calls':      store.get_llm_call_count(),
        'llm_backend':     os.environ.get('LLM_BACKEND', 'mock'),
        'channel_backend': os.environ.get('CHANNEL_BACKEND', 'sim'),
        'generated_at':    datetime.utcnow().isoformat(),
    }


# ── ML metrics ────────────────────────────────────────────────────────────────

@app.get('/ml-metrics')
def ml_metrics():
    import pickle
    base = os.path.join(os.path.dirname(__file__), '..', 'artifacts')
    with open(os.path.join(base, 'metrics.json')) as f:
        metrics = json.load(f)
    with open(os.path.join(base, 'feature_meta.json')) as f:
        meta = json.load(f)
    with open(os.path.join(base, 'model.pkl'), 'rb') as f:
        model = pickle.load(f)

    clf      = model.named_steps['clf']
    prep     = model.named_steps['prep']
    cat_enc  = prep.named_transformers_['cat'].named_steps['ohe']
    cat_names = list(cat_enc.get_feature_names_out(meta['cat_features']))
    all_names = meta['num_features'] + cat_names
    coefs     = clf.coef_[0]
    top_features = sorted(
        [{'feature': n, 'coef': round(float(c), 4)} for n, c in zip(all_names, coefs)],
        key=lambda x: abs(x['coef']), reverse=True,
    )[:8]

    df   = _get_df()
    donors = df[df['role'].isin(['Bridge Donor', 'Emergency Donor'])]
    dist = donors['user_donation_active_status'].str.strip().value_counts().to_dict()
    p    = metrics['precision_inactive']
    r    = metrics['recall_inactive']
    f1   = round(2 * p * r / (p + r), 3) if (p + r) > 0 else 0

    return {**metrics, 'f1_inactive': f1, 'top_features': top_features,
            'churn_distribution': dist,
            'model_type': 'LogisticRegression(class_weight=balanced)'}


# ── Guardrails (read-only) ────────────────────────────────────────────────────

@app.get('/guardrails')
def guardrails():
    return {
        'burnout_cap':      int(os.environ.get('BURNOUT_CAP', '5')),
        'quiet_hours':      f"{os.environ.get('QUIET_HOURS_START','22')}–"
                            f"{os.environ.get('QUIET_HOURS_END','8')} IST",
        'reply_timeout_h':  float(os.environ.get('REPLY_TIMEOUT_HOURS', '24')),
        'llm_daily_cap':    int(os.environ.get('LLM_DAILY_CALL_CAP', '200')),
        'budget_cap_usd':   40.0,
        'budget_alert_usd': float(os.environ.get('BUDGET_ALERT_USD', '30')),
    }


# ── WhatsApp webhook (Meta Cloud API) ────────────────────────────────────────
#
# Two webhook flavours share the same routing logic:
#   Twilio  → POST with form-encoded body (From, Body fields)
#   Meta    → GET for verify challenge, POST with JSON payload
#
# Demo routing: WA_DEMO_PHONE_TO is set → any reply from that number routes
# to the first DONOR_ASKED need, so one phone acts as "the donor" for the demo.


def _route_wa_reply(from_phone: str, text: str, msg_id: str | None, store, df):
    """Shared routing: find the right DONOR_ASKED need and advance via cascade."""
    demo_phone  = os.environ.get('WA_DEMO_PHONE_TO', '').lstrip('+').replace('whatsapp:', '')
    from_clean  = from_phone.lstrip('+').replace('whatsapp:', '')
    asked_needs = store.list_needs(state='DONOR_ASKED')

    target = None
    if demo_phone and from_clean == demo_phone and asked_needs:
        target = asked_needs[0]   # demo: any reply → first waiting need
    else:
        for n in asked_needs:
            donor_phone = _donor_phone(n.get('current_donor_id'), df)
            if donor_phone and donor_phone.lstrip('+') == from_clean:
                target = n
                break

    if target is None:
        print(f'[WA webhook] no DONOR_ASKED need for {from_phone}')
        return

    print(f'[WA webhook] routing "{text}" → need {target["need_id"]}')
    try:
        advance(target['need_id'], Trigger.REPLY,
                {'text': text, 'lang': 'en', 'channel': 'whatsapp', 'msg_id': msg_id},
                df, store)
    except Exception as exc:
        print(f'[WA webhook] advance error: {exc}')


# ── Twilio webhook (form-encoded POST) ───────────────────────────────────────

_EMPTY_TWIML = '<?xml version="1.0"?><Response/>'


@app.post('/whatsapp/twilio')
async def twilio_receive(request: Request):
    """
    Twilio sends incoming WhatsApp messages as form-encoded POST:
      From = whatsapp:+91XXXXXXXXXX
      Body = the message text
      MessageSid = unique ID
    Register this URL in Twilio Console → Messaging → Sandbox → "When a message comes in".

    We parse the urlencoded body with the stdlib instead of `request.form()` so a
    missing `python-multipart` install can never break the webhook. Everything is
    wrapped so we ALWAYS return 2xx TwiML — a non-2xx makes Twilio retry the same
    message repeatedly, which is what floods the logs with identical 500s.
    """
    try:
        raw    = await request.body()
        parsed = parse_qs(raw.decode('utf-8', errors='replace'))

        def field(key):
            vals = parsed.get(key)
            return vals[0] if vals else ''

        text = field('Body')
        if text:
            _route_wa_reply(field('From'), text, field('MessageSid'), _get_store(), _get_df())
    except Exception as exc:
        # Log and still ack — never let a bad payload trigger a Twilio retry storm.
        print(f'[Twilio webhook] error: {exc}')

    return PlainTextResponse(_EMPTY_TWIML, media_type='text/xml')


# ── Meta Cloud API webhook (JSON POST + GET verify) ───────────────────────────

@app.get('/whatsapp/webhook')
def wa_verify(request: Request):
    """Meta webhook verification challenge — echoes hub.challenge if token matches."""
    params       = request.query_params
    mode         = params.get('hub.mode')
    token        = params.get('hub.verify_token')
    challenge    = params.get('hub.challenge')
    verify_token = os.environ.get('WA_VERIFY_TOKEN', 'saarathi-verify')
    if mode == 'subscribe' and token == verify_token:
        return PlainTextResponse(challenge)
    raise HTTPException(403, 'Verification failed')


@app.post('/whatsapp/webhook')
async def wa_receive(request: Request):
    """Meta Cloud API incoming message webhook."""
    body  = await request.json()
    store = _get_store()
    df    = _get_df()
    try:
        for entry in body.get('entry', []):
            for change in entry.get('changes', []):
                for msg in change.get('value', {}).get('messages', []):
                    if msg.get('type') != 'text':
                        continue
                    _route_wa_reply(msg['from'], msg['text']['body'], msg.get('id'), store, df)
    except Exception as exc:
        print(f'[WA webhook] parse error: {exc}')

    # Meta requires HTTP 200 within 20 s — always return OK
    return {'status': 'ok'}


def _donor_phone(_donor_id: str | None, _df) -> str | None:
    """Look up a phone number for a donor_id from the dataframe (future: real phones)."""
    # The current CSV has no real phone numbers — this is the prod extension point.
    # In production, query a secure phone store keyed by user_id.
    return None


# ── Serve frontend static build (single-container deploy) ────────────────────
_frontend_dist = os.path.join(os.path.dirname(__file__), '..', 'frontend', 'dist')
if os.path.isdir(_frontend_dist):
    from fastapi.responses import FileResponse as _FileResponse

    app.mount('/assets', StaticFiles(directory=os.path.join(_frontend_dist, 'assets')), name='assets')

    @app.get('/', include_in_schema=False)
    @app.get('/{_:path}', include_in_schema=False)
    def serve_frontend(_: str = ''):
        return _FileResponse(os.path.join(_frontend_dist, 'index.html'))


# ── AWS Lambda handler ────────────────────────────────────────────────────────
try:
    from mangum import Mangum
    handler = Mangum(app)
except ImportError:
    handler = None
