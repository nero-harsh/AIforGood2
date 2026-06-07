"""State enum + trigger enum for the Need state machine."""
from enum import Enum


class State(str, Enum):
    NEED_RAISED          = 'NEED_RAISED'
    CANDIDATE_SELECTED   = 'CANDIDATE_SELECTED'
    AWAITING_APPROVAL    = 'AWAITING_APPROVAL'
    DONOR_ASKED          = 'DONOR_ASKED'
    REPLY_PARSED         = 'REPLY_PARSED'
    ELIGIBILITY_OK       = 'ELIGIBILITY_OK'
    SCHEDULED            = 'SCHEDULED'
    BLOOD_BANK_NOTIFIED  = 'BLOOD_BANK_NOTIFIED'
    DONATION_CONFIRMED   = 'DONATION_CONFIRMED'
    CLOSED_LOGGED        = 'CLOSED_LOGGED'
    NEEDS_TRIAGE         = 'NEEDS_TRIAGE'
    FAILED               = 'FAILED'


class Trigger(str, Enum):
    INIT            = 'INIT'
    APPROVE         = 'APPROVE'
    SKIP            = 'SKIP'
    EDIT            = 'EDIT'
    TAKEOVER        = 'TAKEOVER'
    REPLY           = 'REPLY'
    TIMEOUT         = 'TIMEOUT'
    BANK_CONFIRM    = 'BANK_CONFIRM'
    BANK_REJECT     = 'BANK_REJECT'
    TRIAGE_RESOLVE  = 'TRIAGE_RESOLVE'


TERMINAL_STATES = {State.CLOSED_LOGGED, State.FAILED}
ACTIVE_STATES   = {
    State.NEED_RAISED, State.CANDIDATE_SELECTED, State.AWAITING_APPROVAL,
    State.DONOR_ASKED, State.REPLY_PARSED, State.ELIGIBILITY_OK,
    State.SCHEDULED, State.BLOOD_BANK_NOTIFIED, State.NEEDS_TRIAGE,
}

# Human-readable labels for the UI
STATE_LABELS = {
    State.NEED_RAISED:         'Need Raised',
    State.CANDIDATE_SELECTED:  'Candidate Selected',
    State.AWAITING_APPROVAL:   'Awaiting Approval',
    State.DONOR_ASKED:         'Donor Asked',
    State.REPLY_PARSED:        'Reply Parsed',
    State.ELIGIBILITY_OK:      'Eligibility OK',
    State.SCHEDULED:           'Scheduled',
    State.BLOOD_BANK_NOTIFIED: 'Bank Notified',
    State.DONATION_CONFIRMED:  'Donation Confirmed',
    State.CLOSED_LOGGED:       'Closed',
    State.NEEDS_TRIAGE:        'Needs Triage',
    State.FAILED:              'Failed',
}
