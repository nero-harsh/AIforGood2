"""
Consent ledger.
OPT-OUT fail-safe: borderline between STOP and anything else → treat as revoked.
In sim/dev mode unknown → allowed (seeded); in live mode unknown → blocked.
"""
import os

_CHANNEL = os.environ.get('CHANNEL_BACKEND', 'sim')


def can_contact(donor_id: str, store) -> bool:
    status = store.get_consent(donor_id)
    if status == 'revoked':
        return False
    if _CHANNEL == 'sim':
        return True          # sim: unknown → allowed (seeded consent for demo)
    return status == 'granted'  # live: unknown → blocked


def opt_out(donor_id: str, store) -> None:
    store.set_consent(donor_id, 'revoked')
    store.log_audit('system', 'OPT_OUT', donor_id=donor_id, reason='STOP received')


def grant_consent(donor_id: str, store) -> None:
    store.set_consent(donor_id, 'granted')
