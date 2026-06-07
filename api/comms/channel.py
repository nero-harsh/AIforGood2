"""
Channel adapters: Sim ($0, demo), Email (SES), WhatsApp via Twilio sandbox or Meta Cloud API.
CHANNEL_BACKEND env: sim | live
WA_PROVIDER env:     twilio (default) | meta

Twilio sandbox is the recommended demo path — zero business verification, 5-minute setup.
Meta Cloud API is the production path (requires WhatsApp Business account).
"""
import json as _json
import os
import urllib.request
from datetime import datetime

CHANNEL_BACKEND = os.environ.get('CHANNEL_BACKEND', 'sim')
WA_PROVIDER     = os.environ.get('WA_PROVIDER', 'twilio')   # twilio | meta

TEMPLATES = {
    'ask': (
        "Hi! A patient in your blood bridge needs support. "
        "Your blood group ({blood_group}) is a match for today's need. "
        "Can you donate this week? Reply YES / NO / LATER 🙏"
    ),
    'confirm_appointment': (
        "Thank you for saying yes! 🙏 "
        "Your appointment is at {center} on {date}. Please bring a valid ID."
    ),
    'thanks': (
        "Thank you for donating! 🩸 You've kept the bridge alive. "
        "We'll update your next eligible date. Take care!"
    ),
    'reschedule': "Thank you for letting us know. We'll follow up on {avail_date}.",
    'nudge': (
        "Hi! We miss you. Your bridge family is counting on donors like you. "
        "When you're ready, reply YES and we'll handle the rest. 🙏"
    ),
    'bank_notify': (
        "[Saarathi · Auto-notification] Bridge donation incoming.\n"
        "Donor blood group: {blood_group}. Need ID: {need_id}.\n"
        "Please prepare for arrival on {date}."
    ),
}


class SimChannel:
    """In-process queue channel — $0, zero network, all dev/demo."""
    _queue: list = []

    def send(self, to: str, text: str, msg_id: str = None) -> dict:
        entry = {'to': to, 'text': text, 'msg_id': msg_id, 'channel': 'sim',
                 'sent_at': datetime.utcnow().isoformat()}
        SimChannel._queue.append(entry)
        return entry

    def render(self, template: str, slots: dict, _lang: str = 'en') -> str:
        tmpl = TEMPLATES.get(template, template)
        try:
            return tmpl.format(**slots)
        except KeyError:
            return tmpl

    @classmethod
    def flush(cls) -> list:
        q = list(cls._queue)
        cls._queue.clear()
        return q


class EmailChannel:
    """AWS SES email. Falls back to sim when not in live mode."""

    def send(self, to: str, text: str, msg_id: str = None) -> dict:
        if CHANNEL_BACKEND != 'live':
            return _sim.send(to, text, msg_id)
        try:
            import boto3
            ses = boto3.client('ses', region_name=os.environ.get('SES_REGION', 'us-east-1'))
            ses.send_email(
                Source=os.environ['SES_FROM_EMAIL'],
                Destination={'ToAddresses': [to]},
                Message={
                    'Subject': {'Data': 'Saarathi · Blood donation coordination'},
                    'Body':    {'Text': {'Data': text}},
                },
            )
            return {'to': to, 'text': text, 'msg_id': msg_id, 'channel': 'email',
                    'sent_at': datetime.utcnow().isoformat()}
        except Exception as exc:
            print(f'[Email] send failed: {exc}')
            return _sim.send(to, text, msg_id)

    def render(self, template: str, slots: dict, lang: str = 'en') -> str:
        return _sim.render(template, slots, lang)


class WhatsAppChannel:
    """
    WhatsApp via Twilio (sandbox, default) or Meta Cloud API (production).

    Twilio sandbox demo mode
    ────────────────────────
    Set WA_PROVIDER=twilio (default) plus:
      TWILIO_ACCOUNT_SID   — from console.twilio.com
      TWILIO_AUTH_TOKEN    — from console.twilio.com
      TWILIO_WA_FROM       — e.g. whatsapp:+14155238886  (sandbox number)
      WA_DEMO_PHONE_TO     — e.g. whatsapp:+91XXXXXXXXXX (your phone / jury phone)

    Because the demo CSV has no real donor phone numbers, every outbound message is
    sent to WA_DEMO_PHONE_TO so the jury actually receives it on their phone.
    Any reply from that number is routed to the first active DONOR_ASKED need.

    Meta Cloud API (production)
    ──────────────────────────
    Set WA_PROVIDER=meta plus:
      WA_PHONE_NUMBER_ID   — from Meta Developer Console
      WA_ACCESS_TOKEN      — permanent system-user token
      WA_DEMO_PHONE_TO     — +91XXXXXXXXXX (without whatsapp: prefix)
    """

    def send(self, to: str, text: str, msg_id: str = None) -> dict:
        if CHANNEL_BACKEND != 'live':
            return _sim.send(to, text, msg_id)

        provider = WA_PROVIDER.lower()
        try:
            if provider == 'twilio':
                return self._send_twilio(to, text, msg_id)
            else:
                return self._send_meta(to, text, msg_id)
        except Exception as exc:
            print(f'[WhatsApp/{provider}] send failed ({exc}), falling back to sim')
            return _sim.send(to, text, msg_id)

    # ── Twilio ────────────────────────────────────────────────────────────────

    def _send_twilio(self, to: str, text: str, _msg_id: str = None) -> dict:
        from twilio.rest import Client  # type: ignore[import-untyped]
        account_sid = os.environ['TWILIO_ACCOUNT_SID']
        auth_token  = os.environ['TWILIO_AUTH_TOKEN']
        from_wa     = os.environ.get('TWILIO_WA_FROM', 'whatsapp:+14155238886')

        # Demo redirect — all sends go to the configured demo phone
        demo_to = os.environ.get('WA_DEMO_PHONE_TO', '')
        send_to = demo_to if demo_to else (
            to if to.startswith('whatsapp:') else f'whatsapp:{to}'
        )

        client = Client(account_sid, auth_token)
        message = client.messages.create(body=text, from_=from_wa, to=send_to)
        print(f'[Twilio] sent to {send_to} (original: {to}), sid={message.sid}')
        return {'to': to, 'text': text, 'msg_id': message.sid,
                'channel': 'whatsapp_twilio', 'sent_at': datetime.utcnow().isoformat()}

    # ── Meta Cloud API ────────────────────────────────────────────────────────

    def _send_meta(self, to: str, text: str, msg_id: str = None) -> dict:
        phone_id     = os.environ['WA_PHONE_NUMBER_ID']
        access_token = os.environ['WA_ACCESS_TOKEN']
        demo_to      = os.environ.get('WA_DEMO_PHONE_TO', '').lstrip('+')
        send_to      = (demo_to or to).lstrip('+')

        payload = _json.dumps({
            'messaging_product': 'whatsapp',
            'to': send_to, 'type': 'text', 'text': {'body': text},
        }).encode()
        req = urllib.request.Request(
            f'https://graph.facebook.com/v19.0/{phone_id}/messages',
            data=payload,
            headers={'Authorization': f'Bearer {access_token}',
                     'Content-Type': 'application/json'},
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            body      = _json.loads(resp.read())
            wa_msg_id = body.get('messages', [{}])[0].get('id', msg_id)
            print(f'[Meta WA] sent to {send_to}, wamid={wa_msg_id}')
            return {'to': to, 'text': text, 'msg_id': wa_msg_id,
                    'channel': 'whatsapp_meta', 'sent_at': datetime.utcnow().isoformat()}

    def render(self, template: str, slots: dict, lang: str = 'en') -> str:
        return _sim.render(template, slots, lang)


_sim = SimChannel()


def get_channel(channel_type: str = 'sim'):
    if CHANNEL_BACKEND == 'sim' or channel_type == 'sim':
        return _sim
    if channel_type == 'email':
        return EmailChannel()
    if channel_type in ('whatsapp', 'wa'):
        return WhatsAppChannel()
    return _sim


def render_message(template: str, slots: dict, lang: str = 'en') -> str:
    return _sim.render(template, slots, lang)
