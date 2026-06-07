import { useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import useFetch from '../hooks/useFetch';
import { motion, AnimatePresence } from 'framer-motion';

export default function CostLedger() {
  const { data } = useFetch(`/api/ledger`, 60000);
  const [open, setOpen] = useState(false);
  
  if (!data) return null;

  return (
    <div className="bg-white border border-slate-100 rounded-2xl shadow-sm overflow-hidden mt-6 hover:shadow-md transition-shadow">
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full px-6 py-4 flex flex-col md:flex-row md:items-center gap-4 text-left bg-slate-50 hover:bg-slate-100 transition-colors"
        aria-expanded={open}
      >
        <span className="font-bold text-sm text-slate-900 shrink-0 flex items-center gap-2">
          <span className="bg-slate-200/50 p-1.5 rounded-lg text-slate-600">💰</span> API Cost Ledger
        </span>
        
        <div className="flex gap-4 md:gap-6 text-sm flex-wrap flex-1">
          <div className="flex flex-col">
            <span className="font-black text-green-600">${data.total_cost_usd.toFixed(4)}</span>
            <span className="text-slate-400 text-[10px] uppercase font-bold tracking-wider">Total Spend</span>
          </div>
          <div className="flex flex-col">
            <span className="font-bold text-slate-700">${data.cost_per_conversation_usd.toFixed(4)}</span>
            <span className="text-slate-400 text-[10px] uppercase font-bold tracking-wider">Per Conversation</span>
          </div>
          <div className="flex flex-col">
            <span className="font-bold text-green-600">{data.pct_handled_without_llm.toFixed(1)}%</span>
            <span className="text-slate-400 text-[10px] uppercase font-bold tracking-wider">Handled without LLM</span>
          </div>
          <div className="flex flex-col">
            <span className="font-bold text-blue-600">${data.budget_headroom_usd.toFixed(2)}</span>
            <span className="text-slate-400 text-[10px] uppercase font-bold tracking-wider">Headroom of $40</span>
          </div>
        </div>
        
        <span className="text-slate-400 hidden md:block">
          {open ? <ChevronUp className="w-5 h-5" /> : <ChevronDown className="w-5 h-5" />}
        </span>
      </button>

      <AnimatePresence>
        {open && (
          <motion.div 
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden"
          >
            <div className="px-6 pb-6 pt-4 border-t border-slate-100 bg-white">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
                {[
                  [`${data.llm_calls}`, 'LLM calls fired', 'text-slate-900'],
                  [`${data.total_messages}`, 'Messages total', 'text-slate-900'],
                  [`$${data.national_projection_usd}`, 'National-scale projection', 'text-green-600'],
                  [`${data.active_needs} active / ${data.closed_needs} closed`, 'Needs', 'text-blue-600'],
                ].map(([v, l, c]) => (
                  <div key={l} className="bg-slate-50 rounded-xl p-4 border border-slate-100">
                    <div className={`font-black text-lg tabular-nums ${c}`}>{v}</div>
                    <div className="text-[11px] font-medium text-slate-500 mt-1">{l}</div>
                  </div>
                ))}
              </div>
              <p className="text-[11px] text-slate-400 bg-slate-50 inline-block px-3 py-1.5 rounded-md font-medium">
                <span className="font-bold">Note:</span> {data.national_projection_note}
              </p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
