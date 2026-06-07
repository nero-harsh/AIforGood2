export const TIER_STYLE = {
  critical: 'bg-red-50 text-red-700 border border-red-200',
  watch:    'bg-amber-50 text-amber-700 border border-amber-200',
  safe:     'bg-green-50 text-green-700 border border-green-200',
  unknown:  'bg-slate-50 text-slate-500 border border-slate-200',
};

export const TIER_DOT = {
  critical: 'bg-red-500', 
  watch: 'bg-amber-400', 
  safe: 'bg-green-500', 
  unknown: 'bg-slate-400',
};

export const STATE_COLOR = {
  NEED_RAISED:         'bg-slate-100 text-slate-700',
  CANDIDATE_SELECTED:  'bg-blue-50 text-blue-700 border border-blue-100',
  AWAITING_APPROVAL:   'bg-amber-50 text-amber-800 border border-amber-100',
  DONOR_ASKED:         'bg-purple-50 text-purple-700 border border-purple-100',
  REPLY_PARSED:        'bg-indigo-50 text-indigo-700 border border-indigo-100',
  ELIGIBILITY_OK:      'bg-teal-50 text-teal-700 border border-teal-100',
  SCHEDULED:           'bg-cyan-50 text-cyan-700 border border-cyan-100',
  BLOOD_BANK_NOTIFIED: 'bg-sky-50 text-sky-700 border border-sky-100',
  DONATION_CONFIRMED:  'bg-green-50 text-green-700 border border-green-100',
  CLOSED_LOGGED:       'bg-green-100 text-green-800',
  NEEDS_TRIAGE:        'bg-red-50 text-red-700 border border-red-200',
  FAILED:              'bg-slate-100 text-slate-500',
};

// Sort priority — triage first, done last
export const STATE_PRIORITY = {
  NEEDS_TRIAGE: 1, 
  AWAITING_APPROVAL: 2, 
  CANDIDATE_SELECTED: 3,
  DONOR_ASKED: 4, 
  REPLY_PARSED: 5, 
  BLOOD_BANK_NOTIFIED: 6,
  ELIGIBILITY_OK: 7, 
  SCHEDULED: 8, 
  NEED_RAISED: 9,
  DONATION_CONFIRMED: 10, 
  CLOSED_LOGGED: 11, 
  FAILED: 12,
};

export const ACTIVE_STATES = new Set([
  'NEED_RAISED', 'CANDIDATE_SELECTED', 'AWAITING_APPROVAL', 'DONOR_ASKED',
  'REPLY_PARSED', 'ELIGIBILITY_OK', 'SCHEDULED', 'BLOOD_BANK_NOTIFIED', 'DONATION_CONFIRMED',
]);

// Per-filter active color — matches STATE_COLOR semantics
export const FILTER_ACTIVE = {
  all:         'bg-slate-800 text-white shadow-sm',
  active:      'bg-red-600 text-white shadow-sm shadow-red-600/20',
  triage:      'bg-red-700 text-white shadow-sm shadow-red-700/20',
  closed:      'bg-green-600 text-white shadow-sm shadow-green-600/20',
  need_raised: 'bg-slate-600 text-white shadow-sm',
  awaiting:    'bg-amber-500 text-white shadow-sm',
  donor_asked: 'bg-purple-600 text-white shadow-sm',
};
