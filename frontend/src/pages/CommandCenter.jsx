import { useState, useRef, useEffect } from 'react';
import { useOutletContext } from 'react-router-dom';
import useFetch from '../hooks/useFetch';
import { apiCall } from '../utils/api';
import { STATE_COLOR, STATE_PRIORITY, ACTIVE_STATES } from '../utils/constants';
import Btn from '../components/ui/Btn';
import StatChip from '../components/ui/StatChip';
import Badge from '../components/ui/Badge';
import { AlertCircle, CheckCircle2, XCircle, RefreshCw, X, Shield, Droplets, Search, Clock } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

function NeedCard({ need, onAction, onRefresh }) {
  const [busy, setBusy] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [reply, setReply] = useState('');
  const [showReply, setShowReply] = useState(false);
  const inputRef = useRef(null);

  const act = async (path, body) => {
    setBusy(true);
    try { 
      const res = await apiCall(`/needs/${need.need_id}${path}`, 'POST', body); 
      onAction(res, path); 
    } catch (e) { 
      alert(e.message); 
    } finally { 
      setBusy(false); 
    }
  };

  const handleRefresh = async () => {
    setRefreshing(true);
    try { await onRefresh?.(); } finally { setRefreshing(false); }
  };

  const sendReply = () => {
    if (!reply.trim()) return;
    act('/reply', { text: reply, lang: 'en', channel: 'sim' });
    setShowReply(false);
    setReply('');
  };

  useEffect(() => {
    if (showReply) inputRef.current?.focus();
  }, [showReply]);

  const s = need.state || '';
  const stCls = STATE_COLOR[s] || 'bg-slate-50 text-slate-600 border border-slate-100';
  const isDone    = s === 'CLOSED_LOGGED';
  const isFailed  = s === 'FAILED';
  const isTriage  = s === 'NEEDS_TRIAGE';
  const isApprove = s === 'AWAITING_APPROVAL' || s === 'CANDIDATE_SELECTED';
  const isAsked   = s === 'DONOR_ASKED';
  const isBankWait = s === 'BLOOD_BANK_NOTIFIED';

  return (
    <motion.div 
      layout
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className={`rounded-2xl bg-white shadow-sm transition-all hover:shadow-md border ${
      isTriage ? 'border-red-200 shadow-red-100' :
      isDone   ? 'border-green-100 bg-green-50/30'  :
      isFailed ? 'border-slate-100 bg-slate-50/50'   :
                  'border-slate-100'
      }`}>
      {/* Card header */}
      <div className="px-5 pt-5 pb-4 border-b border-slate-50/50">
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`inline-flex items-center px-2.5 py-1 rounded-lg text-xs font-bold tracking-tight ${stCls}`}>
              {need.state_label || s.replace(/_/g, ' ')}
            </span>
            {isTriage && <Badge label="⚠ Triage" variant="pulse" pulse />}
            {need.blood_group && (
              <span className="inline-flex items-center px-2.5 py-1 rounded-lg text-xs font-bold bg-red-50 text-red-600 border border-red-100">
                {need.blood_group}
              </span>
            )}
          </div>

          <div className="flex items-center gap-3 shrink-0">
            {need.due_date && (
              <div className="text-right">
                <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Due</div>
                <div className="text-xs font-bold text-slate-700">{need.due_date.slice(0, 10)}</div>
              </div>
            )}
            <button
              onClick={handleRefresh}
              disabled={refreshing || busy}
              className={`p-1.5 rounded-lg text-slate-400 hover:text-slate-900 hover:bg-slate-100 transition-colors disabled:opacity-40 ${refreshing ? 'animate-spin' : ''}`}
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>
        </div>

        {need.current_donor_id && (
          <div className="mt-3 flex items-center gap-2 text-xs font-medium text-slate-500">
            <Shield className="w-3.5 h-3.5 text-slate-400" />
            Assigned Donor: 
            <span className="font-mono text-[11px] bg-slate-100 text-slate-700 px-2 py-0.5 rounded-md border border-slate-200/60">
              {need.current_donor_id.slice(0, 8)}…
            </span>
          </div>
        )}

        {need.responded_at && (
          <div className="mt-2.5 flex items-center gap-2 text-xs font-medium text-slate-500">
            <Clock className="w-3.5 h-3.5 text-emerald-500" />
            Donor Responded: 
            <span className="font-mono text-[11px] bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded-md border border-emerald-200/60 font-bold">
              {need.responded_at.slice(11, 16)} (UTC)
            </span>
          </div>
        )}
      </div>

      {/* Next action preview */}
      {need.next_action && (
        <div className="mx-5 mt-4 bg-blue-50/50 border border-blue-100 rounded-xl px-4 py-3">
          <div className="text-[10px] font-bold text-blue-600 uppercase tracking-wider mb-1">Next Action</div>
          <div className="text-sm text-blue-900 font-medium leading-tight">{need.next_action.description}</div>
          {need.next_action_at && (
            <div className="text-[11px] font-medium text-blue-500 mt-1">
              Scheduled at: {need.next_action_at.slice(0, 16).replace('T', ' ')}
            </div>
          )}
        </div>
      )}

      {/* Action buttons */}
      {!isDone && !isFailed && (
        <div className="px-5 py-4 flex flex-wrap gap-2.5">
          {s === 'NEED_RAISED' && (
            <Btn onClick={() => act('/init')} disabled={busy} variant="primary">Initiate Outreach</Btn>
          )}

          {isApprove && (
            <>
              <Btn onClick={() => act('/approve')} disabled={busy} variant="primary">Approve Candidate</Btn>
              {s === 'AWAITING_APPROVAL' && (
                <>
                  <Btn onClick={() => act('/skip')} disabled={busy} variant="outline">Skip →</Btn>
                  <Btn onClick={() => act('/takeover')} disabled={busy} variant="warning">Manual Takeover</Btn>
                </>
              )}
            </>
          )}

          {isAsked && (
            <>
              <Btn onClick={() => setShowReply(r => !r)} variant="outline">
                {showReply ? 'Cancel Inject' : 'Inject Reply'}
              </Btn>
              <Btn onClick={() => act('/timeout')} disabled={busy} variant="ghost">Force Timeout</Btn>
            </>
          )}

          {isBankWait && (
            <>
              <Btn onClick={() => act('/bank-confirm')} disabled={busy} variant="success">Bank Confirmed</Btn>
              <Btn onClick={() => act('/bank-reject')} disabled={busy} variant="danger">Rejected</Btn>
            </>
          )}

          {isTriage && (
            <>
              <Btn onClick={() => act('/triage-resolve', { intent: 'YES' })} disabled={busy} variant="success">Yes (Willing)</Btn>
              <Btn onClick={() => act('/triage-resolve', { intent: 'NO' })}  disabled={busy} variant="danger">No (Declined)</Btn>
              <Btn onClick={() => act('/triage-resolve', { intent: 'LATER' })} disabled={busy} variant="warning">Later</Btn>
            </>
          )}
        </div>
      )}

      {/* Reply injector */}
      <AnimatePresence>
        {showReply && (
          <motion.div 
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="px-5 pb-4 overflow-hidden"
          >
            <div className="flex gap-2">
              <input
                ref={inputRef}
                className="flex-1 border border-slate-200 rounded-lg px-4 py-2 text-sm bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all placeholder:text-slate-400"
                placeholder="Simulate WhatsApp reply (e.g. 'yes coming')"
                value={reply}
                onChange={e => setReply(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') sendReply() }}
              />
              <Btn onClick={sendReply} disabled={!reply.trim() || busy} variant="secondary">Send</Btn>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Terminal states */}
      {isDone && (
        <div className="px-5 py-4 text-sm text-green-700 font-medium flex items-center gap-2 bg-green-50/50 rounded-b-2xl border-t border-green-100">
          <CheckCircle2 className="w-5 h-5" /> Case Closed — Donation Complete
        </div>
      )}
      {isFailed && (
        <div className="px-5 py-4 text-sm text-slate-500 font-medium flex items-center gap-2 bg-slate-50 rounded-b-2xl border-t border-slate-100">
          <XCircle className="w-5 h-5" /> Exhausted — No eligible donors found
        </div>
      )}
    </motion.div>
  );
}

// ... (Rest of CommandCenter component containing TriageInbox, NeedsBoard, CostLedger)

const LAYER_INFO = {
  0: { name: 'Layer 0: Regular Expressions', tech: 'Deterministic RegEx engine', cost: '$0.00', color: 'border-slate-200 bg-slate-50 text-slate-700' },
  1: { name: 'Layer 1: Local Machine Learning', tech: 'Scikit-Learn TF-IDF + LogReg', cost: '$0.00', color: 'border-blue-200 bg-blue-50/50 text-blue-800' },
  2: { name: 'Layer 2: Structured Cloud LLM', tech: 'LangChain + AWS Bedrock Nova Micro', cost: '~$0.0001', color: 'border-purple-200 bg-purple-50/50 text-purple-800' },
  3: { name: 'Layer 3: Conversational Q&A Agent', tech: 'LangGraph + Claude Haiku Concierge', cost: '~$0.0010', color: 'border-amber-200 bg-amber-50/50 text-amber-800' },
};

export default function CommandCenter() {
  const { simResult, stats, refetchStats, handleReset } = useOutletContext();
  const { data: needs, loading, error: needsError, refetch } = useFetch(`/api/needs`, 30000);
  const [toast, setToast] = useState(null);
  const [lastSeenReplyTs, setLastSeenReplyTs] = useState('');
  const isFirstLoad = useRef(true);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => {
      setToast(null);
    }, 8000);
    return () => clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    if (!needs || needs.length === 0) return;

    let latestEvent = null;
    let latestNeedId = null;

    needs.forEach(n => {
      const hist = n.history || [];
      const replyEv = [...hist].reverse().find(ev => ev.to === 'REPLY_PARSED');
      if (replyEv) {
        if (!latestEvent || replyEv.ts > latestEvent.ts) {
          latestEvent = replyEv;
          latestNeedId = n.need_id;
        }
      }
    });

    if (latestEvent) {
      if (isFirstLoad.current) {
        setLastSeenReplyTs(latestEvent.ts);
        isFirstLoad.current = false;
      } else if (latestEvent.ts > lastSeenReplyTs) {
        setLastSeenReplyTs(latestEvent.ts);
        setToast({
          intent: latestEvent.intent,
          layer: latestEvent.layer !== undefined ? latestEvent.layer : 0,
          llm_used: latestEvent.llm_used,
          need_id: latestNeedId
        });
      }
    } else {
      isFirstLoad.current = false;
    }
  }, [needs, lastSeenReplyTs]);

  const handleAction = () => {
    refetch();
    refetchStats();
  };

  return (
    <div className="space-y-6">
      {/* Cascading Route Toast / Pop-up */}
      <AnimatePresence>
        {toast && (
          <motion.div
            initial={{ opacity: 0, y: 50, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 20, scale: 0.95 }}
            transition={{ type: 'spring', damping: 25, stiffness: 350 }}
            className="fixed bottom-6 right-6 z-50 w-full max-w-sm bg-white/95 backdrop-blur-md border border-slate-200 shadow-2xl rounded-2xl p-5 overflow-hidden"
          >
            <div className="flex items-start justify-between gap-4">
              <div className="flex items-center gap-2">
                <Shield className="w-5 h-5 text-indigo-600 animate-pulse" />
                <h3 className="font-bold text-slate-900 text-sm">IMR Cascade Success</h3>
              </div>
              <button
                onClick={() => setToast(null)}
                className="text-slate-400 hover:text-slate-600 p-0.5 rounded-lg hover:bg-slate-100 transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="mt-3.5 space-y-3">
              <div className="text-xs font-semibold text-slate-500">
                Incoming message from donor <span className="font-mono text-[10px] bg-slate-100 text-slate-600 px-1.5 py-0.5 rounded">{toast.need_id.slice(0, 8)}...</span> was classified:
              </div>

              <div className="flex items-center justify-between gap-2 bg-slate-50 border border-slate-100 rounded-xl px-3.5 py-2.5">
                <div>
                  <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Detected Intent</div>
                  <div className="text-sm font-extrabold text-slate-800">{toast.intent}</div>
                </div>
                <div className="text-right">
                  <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[10px] font-extrabold uppercase tracking-tight ${
                    toast.intent === 'YES' ? 'bg-green-100 text-green-700' :
                    toast.intent === 'NO' ? 'bg-red-100 text-red-700' :
                    toast.intent === 'LATER' ? 'bg-amber-100 text-amber-700' :
                    toast.intent === 'QUESTION' ? 'bg-blue-100 text-blue-700' :
                    'bg-slate-100 text-slate-700'
                  }`}>
                    {toast.intent}
                  </span>
                </div>
              </div>

              {LAYER_INFO[toast.layer] && (
                <div className={`border rounded-xl p-3.5 space-y-2 ${LAYER_INFO[toast.layer].color}`}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-extrabold tracking-tight">{LAYER_INFO[toast.layer].name}</span>
                    <span className="font-mono text-[11px] font-black">{LAYER_INFO[toast.layer].cost}</span>
                  </div>
                  <div className="text-[11px] opacity-80 leading-normal font-medium">
                    {LAYER_INFO[toast.layer].tech}
                  </div>
                </div>
              )}
            </div>

            <motion.div 
              initial={{ width: '100%' }}
              animate={{ width: '0%' }}
              transition={{ duration: 8, ease: 'linear' }}
              className="absolute bottom-0 left-0 h-1 bg-indigo-600"
            />
          </motion.div>
        )}
      </AnimatePresence>

      {/* Simulation Result Alert */}
      <AnimatePresence>
        {simResult && (
          <motion.div 
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, height: 0 }}
            className="bg-amber-50 border border-amber-200 rounded-2xl p-5 flex items-start gap-4 shadow-sm"
          >
            <AlertCircle className="text-amber-600 w-6 h-6 shrink-0 mt-0.5" />
            <div className="flex-1">
              <div className="text-base font-bold text-amber-900 mb-1">Simulation Complete</div>
              <div className="text-sm font-medium text-amber-800">
                Processed {simResult.needs_driven} need{simResult.needs_driven !== 1 ? 's' : ''}.
              </div>
              <div className="text-[11px] text-amber-700/80 mt-2 font-medium">All interactions were simulated safely without sending real messages.</div>
            </div>
            <button onClick={handleReset} className="text-amber-500 hover:text-amber-800 p-1 hover:bg-amber-100 rounded-lg transition-colors">
              <X className="w-5 h-5" />
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Stats Strip */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-4">
          <StatChip label="Active Needs" value={stats.active_needs ?? 0} color="text-blue-600" />
          <StatChip label="Need Triage" value={stats.triage_count ?? 0} color="text-red-600" sublabel="Requires Attention" />
          <StatChip label="Awaiting OK" value={stats.needs_counts?.AWAITING_APPROVAL ?? 0} color="text-amber-600" />
          <StatChip label="Donor Asked" value={stats.needs_counts?.DONOR_ASKED ?? 0} color="text-purple-600" />
          <StatChip label="Closed" value={stats.needs_counts?.CLOSED_LOGGED ?? 0} color="text-green-600" />
          <StatChip label="Critical" value={stats.tier_counts?.critical ?? 0} color="text-red-600" sublabel="Low Coverage" />
          <StatChip label="Automation" value={`${stats.pct_no_llm ?? 99}%`} color="text-slate-800" sublabel="No-LLM Rate" />
        </div>
      )}

      {loading && !needs && (
        <div className="flex flex-col items-center justify-center py-24 text-slate-400">
          <RefreshCw className="w-8 h-8 animate-spin mb-4 text-slate-300" />
          <p className="text-sm font-medium">Syncing Command Center...</p>
        </div>
      )}

      {needsError && !loading && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-5 py-4 rounded-xl flex items-center justify-between">
          <div className="flex items-center gap-3">
            <XCircle className="w-5 h-5" />
            <span className="text-sm font-bold">Connection failed. Showing stale data.</span>
          </div>
          <Btn onClick={refetch} variant="danger">Retry Connection</Btn>
        </div>
      )}

      {!loading && needs && (
        <div className="grid grid-cols-1 lg:grid-cols-[340px_1fr] gap-6 min-h-[600px] items-start">
          <TriageInbox needs={needs} onAction={handleAction} onRefresh={refetch} />
          <NeedsBoard needs={needs} onAction={handleAction} onRefresh={refetch} />
        </div>
      )}
    </div>
  );
}

// Minimal implementations of TriageInbox and NeedsBoard for completeness
function TriageInbox({ needs, onAction, onRefresh }) {
  const triage = needs?.filter(n => n.state === 'NEEDS_TRIAGE') || [];
  return (
    <div className="bg-white rounded-2xl border border-red-100 shadow-sm flex flex-col sticky top-24">
      <div className="p-5 border-b border-red-50 flex items-center justify-between">
        <h2 className="font-bold text-slate-900 flex items-center gap-2">
          <AlertCircle className="w-5 h-5 text-red-500" /> Action Required
        </h2>
        {triage.length > 0 && (
          <span className="bg-red-600 text-white text-[11px] font-bold px-2.5 py-0.5 rounded-full shadow-sm shadow-red-600/20">{triage.length}</span>
        )}
      </div>
      <div className="p-4 max-h-[calc(100vh-200px)] overflow-y-auto space-y-4">
        {triage.length === 0 ? (
          <div className="text-center py-12">
            <CheckCircle2 className="w-10 h-10 text-green-400 mx-auto mb-3" />
            <p className="text-sm font-bold text-slate-700">All Clear</p>
            <p className="text-xs font-medium text-slate-400 mt-1">AI is handling everything automatically.</p>
          </div>
        ) : (
          triage.map(n => <NeedCard key={n.need_id} need={n} onAction={onAction} onRefresh={onRefresh} />)
        )}
      </div>
    </div>
  );
}

function NeedsBoard({ needs, onAction, onRefresh }) {
  const [filter, setFilter] = useState('active');
  const [searchQuery, setSearchQuery] = useState('');
  const stOf = n => String(n.state || '').trim().replace(/^.*\./, '');
  
  const sorted = needs?.filter(n => {
    // 1. Filter by state
    const st = stOf(n);
    let stateMatch = false;
    if (filter === 'active') stateMatch = ACTIVE_STATES.has(st);
    else if (filter === 'all') stateMatch = true;
    else stateMatch = st === filter.toUpperCase();

    // 2. Filter by search query
    let searchMatch = true;
    if (searchQuery.trim() !== '') {
      const query = searchQuery.toLowerCase();
      const searchable = `
        ${n.need_id} 
        ${n.blood_group} 
        ${n.current_donor_id} 
        ${n.state_label} 
        ${n.state}
      `.toLowerCase();
      searchMatch = searchable.includes(query);
    }

    return stateMatch && searchMatch;
  }).sort((a, b) => (STATE_PRIORITY[a.state] ?? 99) - (STATE_PRIORITY[b.state] ?? 99)) || [];

  return (
    <div className="bg-white rounded-2xl border border-slate-100 shadow-sm flex flex-col min-h-full">
      <div className="p-5 border-b border-slate-50 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <h2 className="font-bold text-slate-900">Active Operations</h2>
        <div className="flex items-center gap-2 overflow-x-auto pb-1 sm:pb-0 hide-scrollbar">
          {['active', 'all', 'closed_logged'].map(f => (
            <button 
              key={f} onClick={() => setFilter(f)}
              className={`px-4 py-2 rounded-xl text-xs font-bold capitalize transition-all whitespace-nowrap ${
                filter === f ? 'bg-slate-900 text-white shadow-md' : 'bg-slate-50 text-slate-600 hover:bg-slate-100'
              }`}
            >
              {f.replace('_', ' ')}
            </button>
          ))}
        </div>
      </div>
      
      {/* Search Bar & Sub-filters */}
      <div className="px-5 py-3 border-b border-slate-50 bg-slate-50/50 flex flex-col xl:flex-row xl:items-center gap-4">
        <div className="relative w-full max-w-md shrink-0">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input 
            type="text" 
            placeholder="Search operations by ID, blood group, donor ID..." 
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-4 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all placeholder:text-slate-400"
          />
        </div>
        
        <div className="flex items-center gap-2 overflow-x-auto hide-scrollbar w-full">
          {['need_raised', 'awaiting_approval', 'donor_asked', 'blood_bank_notified'].map(f => (
            <button 
              key={f} onClick={() => setFilter(f)}
              className={`px-3 py-1.5 rounded-lg text-[11px] font-bold uppercase tracking-wider transition-all whitespace-nowrap ${
                filter === f ? 'bg-blue-100 text-blue-700 border border-blue-200' : 'bg-white border border-slate-200 text-slate-500 hover:bg-slate-50'
              }`}
            >
              {f.replace(/_/g, ' ')}
            </button>
          ))}
        </div>
      </div>

      <div className="p-5 flex-1 grid grid-cols-1 md:grid-cols-2 gap-5 items-start content-start bg-slate-50/20">
        {sorted.length === 0 ? (
          <div className="col-span-full text-center py-20">
            <Droplets className="w-12 h-12 text-slate-200 mx-auto mb-4" />
            <p className="text-base font-bold text-slate-600">No operations found</p>
            <p className="text-sm font-medium text-slate-400 mt-1">Try changing your filters or run a simulation.</p>
          </div>
        ) : (
          sorted.map(n => <NeedCard key={n.need_id} need={n} onAction={onAction} onRefresh={onRefresh} />)
        )}
      </div>
    </div>
  );
}
