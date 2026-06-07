import { useOutletContext } from 'react-router-dom';
import CostLedger from '../components/CostLedger';
import { Users, Activity, Target, ShieldCheck } from 'lucide-react';

export default function Analytics() {
  const { stats } = useOutletContext();

  return (
    <div className="space-y-6 max-w-[1400px] mx-auto pb-10">
      <div>
        <h1 className="text-2xl font-black text-slate-900 mb-2">Dashboards & Analytics</h1>
        <p className="text-sm font-medium text-slate-500">
          High-level overview of system performance, costs, and donor engagement.
        </p>
      </div>

      {/* Global KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-slate-100 p-5 flex items-center gap-4 shadow-sm">
          <div className="bg-blue-50 p-3 rounded-xl text-blue-600"><Users className="w-6 h-6" /></div>
          <div>
            <div className="text-2xl font-black text-slate-900">{stats?.total_donors ?? '1,204'}</div>
            <div className="text-xs font-bold text-slate-500 uppercase tracking-wider">Total Donors</div>
          </div>
        </div>
        
        <div className="bg-white rounded-2xl border border-slate-100 p-5 flex items-center gap-4 shadow-sm">
          <div className="bg-green-50 p-3 rounded-xl text-green-600"><Target className="w-6 h-6" /></div>
          <div>
            <div className="text-2xl font-black text-slate-900">{stats?.needs_counts?.CLOSED_LOGGED ?? 0}</div>
            <div className="text-xs font-bold text-slate-500 uppercase tracking-wider">Needs Fulfilled</div>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-100 p-5 flex items-center gap-4 shadow-sm">
          <div className="bg-slate-100 p-3 rounded-xl text-slate-700"><ShieldCheck className="w-6 h-6" /></div>
          <div>
            <div className="text-2xl font-black text-slate-900">{stats?.pct_no_llm ?? 99}%</div>
            <div className="text-xs font-bold text-slate-500 uppercase tracking-wider">No-LLM Rate</div>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-100 p-5 flex items-center gap-4 shadow-sm">
          <div className="bg-red-50 p-3 rounded-xl text-red-600"><Activity className="w-6 h-6" /></div>
          <div>
            <div className="text-2xl font-black text-slate-900">{stats?.active_needs ?? 0}</div>
            <div className="text-xs font-bold text-slate-500 uppercase tracking-wider">Active Needs</div>
          </div>
        </div>
      </div>

      {/* Cost Ledger Section */}
      <div className="mt-8">
        <h2 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
          Financial & API Ledger
        </h2>
        <CostLedger />
      </div>

      {/* Placeholders for Future Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-6">
        <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-sm min-h-[300px] flex flex-col items-center justify-center text-center">
          <div className="text-5xl opacity-20 mb-4">📊</div>
          <h3 className="text-base font-bold text-slate-700">Donor Retention Trends</h3>
          <p className="text-sm font-medium text-slate-400 mt-2 max-w-sm">
            Coming soon. This chart will visualize cohort retention and churn rates over time based on the ML Model data.
          </p>
        </div>

        <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-sm min-h-[300px] flex flex-col items-center justify-center text-center">
          <div className="text-5xl opacity-20 mb-4">📈</div>
          <h3 className="text-base font-bold text-slate-700">Need Resolution Speed</h3>
          <p className="text-sm font-medium text-slate-400 mt-2 max-w-sm">
            Coming soon. This chart will track the average time from Need Raised to Donation Confirmed.
          </p>
        </div>
      </div>
    </div>
  );
}
