"""
Declarative guardrails checked before every outreach.
Returns None if OK, or a violation string if blocked.
"""
import os
from datetime import datetime, timezone

BURNOUT_CAP      = int(os.environ.get('BURNOUT_CAP', '5'))
QUIET_START_IST  = int(os.environ.get('QUIET_HOURS_START', '22'))  # 10 PM IST
QUIET_END_IST    = int(os.environ.get('QUIET_HOURS_END', '8'))     # 8 AM IST
IST_OFFSET       = 5  # UTC+5:30 approximated as +5


def _ist_hour() -> int:
    return (datetime.now(timezone.utc).hour + IST_OFFSET) % 24


def check_guardrails(donor_id: str, store) -> str | None:
    # Quiet hours don't apply in sim/dev mode or when explicitly disabled for testing
    if os.environ.get('CHANNEL_BACKEND', 'sim') == 'sim':
        return None
    if os.environ.get('DISABLE_QUIET_HOURS', '').lower() in ('1', 'true', 'yes'):
        return None
    hour = _ist_hour()
    if QUIET_START_IST > QUIET_END_IST:
        in_quiet = hour >= QUIET_START_IST or hour < QUIET_END_IST
    else:
        in_quiet = QUIET_START_IST <= hour < QUIET_END_IST
    if in_quiet:
        return 'quiet_hours'
    return None
