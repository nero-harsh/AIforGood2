import { useState } from 'react';
import useFetch from '../hooks/useFetch';
import { TIER_STYLE, TIER_DOT } from '../utils/constants';

export default function Bridges() {
  const [sel, setSel] = useState(null);
  const [filter, setFilter] = useState('all');
  const { data: bridges, loading } = useFetch(`/api/bridges`);
  const { data: forecast } = useFetch(sel ? `/api/forecast/${sel}` : null);
  const { data: match } = useFetch(sel ? `/api/match/${sel}` : null);

  const shown = filter === 'all'
    ? bridges
    : bridges?.filter(b => b.tier === filter);

  const tierCount = t => bridges?.filter(b => b.tier === t).length ?? 0;

  return (
    <div className="h-[calc(100vh-140px)] min-h-[600px] flex flex-col">
      {/* Tier filter */}
      <div className="flex items-center gap-2 mb-6 overflow-x-auto pb-2">
        {['all', 'critical', 'watch', 'safe'].map(f => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`px-5 py-2.5 rounded-xl text-xs font-bold capitalize transition-all whitespace-nowrap ${
              filter === f 
                ? 'bg-slate-900 text-white shadow-md' 
                : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50 hover:text-slate-900 shadow-sm'
            }`}
          >
            {f === 'all' ? `All Bridges (${bridges?.length ?? 0})` : `${f} (${tierCount(f)})`}
          </button>
        ))}
      </div>

      <div className="flex flex-col md:flex-row gap-6 flex-1 min-h-0">
        {/* Bridge list */}
        <div className="w-full md:w-80 shrink-0 bg-white rounded-2xl border border-slate-100 shadow-sm flex flex-col h-full overflow-hidden">
          <div className="p-4 border-b border-slate-50 bg-slate-50/50">
            <h2 className="font-bold text-slate-900">Coverage Hubs</h2>
          </div>
          {loading ? (
            <div className="flex-1 flex items-center justify-center text-slate-400 text-sm">Loading bridges...</div>
          ) : (
            <div className="overflow-y-auto flex-1 p-3 space-y-2">
              {shown?.map(b => (
                <button
                  key={b.bridge_id}
                  onClick={() => setSel(b.bridge_id)}
                  className={`w-full text-left p-4 rounded-xl border transition-all ${
                    sel === b.bridge_id 
                      ? 'border-red-200 bg-red-50/50 shadow-sm' 
                      : 'border-transparent hover:border-slate-200 hover:bg-slate-50 hover:shadow-sm'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className={`text-[10px] font-bold uppercase px-2.5 py-1 rounded-lg ${TIER_STYLE[b.tier]}`}>
                      {b.tier}
                    </span>
                    <span className="text-xs font-bold text-slate-500 bg-slate-100 px-2 py-0.5 rounded-md">
                      {b.bridge_blood_group || 'Any'}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 text-[11px] font-medium text-slate-500">
                    <span className={`w-2.5 h-2.5 rounded-full shrink-0 shadow-sm ${TIER_DOT[b.tier]}`} aria-hidden />
                    <span>{b.eligible_count} eligible</span>
                    <span className="text-slate-300">•</span>
                    <span className={b.coverage_ratio < 0.5 ? 'text-red-600 font-bold' : ''}>
                      {Math.round((b.coverage_ratio ?? 0) * 100)}% coverage
                    </span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Bridge detail */}
        <div className="flex-1 overflow-y-auto space-y-6 md:pr-2 pb-6">
          {!sel ? (
            <div className="flex items-center justify-center h-full text-slate-400 bg-white rounded-2xl border border-slate-100 border-dashed shadow-sm">
              <div className="text-center p-8">
                <div className="text-5xl mb-4 opacity-50 grayscale" aria-hidden>🩸</div>
                <p className="text-base font-bold text-slate-600 mb-1">Select a bridge to view details</p>
                <p className="text-sm font-medium text-slate-400">Coverage forecast and ranked donor shortlist appear here.</p>
              </div>
            </div>
          ) : (
            <>
              {forecast && (
                <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-6 lg:p-8">
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 mb-6">
                    <div>
                      <h2 className="text-xl font-bold text-slate-900 mb-1">30-Day Forecast</h2>
                      <p className="font-mono text-xs font-medium bg-slate-100 text-slate-500 px-2 py-1 rounded inline-block break-all">
                        {sel}
                      </p>
                    </div>
                    <span className={`text-xs font-bold uppercase px-3.5 py-1.5 rounded-lg shadow-sm ${TIER_STYLE[forecast.tier]}`}>
                      Status: {forecast.tier}
                    </span>
                  </div>
                  
                  <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
                    {[
                      ['Blood Group', forecast.bridge_blood_group || '—', 'text-slate-900'],
                      ['Coverage', `${Math.round((forecast.coverage_ratio ?? 0) * 100)}%`,
                        forecast.coverage_ratio < 0.5 ? 'text-red-600' : forecast.coverage_ratio < 1 ? 'text-amber-600' : 'text-green-600'],
                      ['Eligible Pool', forecast.eligible_count, 'text-slate-900'],
                      ['High Churn Risk', forecast.high_churn_count, forecast.high_churn_count > 0 ? 'text-red-600' : 'text-slate-900'],
                    ].map(([l, v, c]) => (
                      <div key={l} className="bg-slate-50 rounded-xl p-4 border border-slate-100">
                        <div className={`text-2xl font-black tracking-tight ${c}`}>{v}</div>
                        <div className="text-[11px] font-bold text-slate-500 mt-1 uppercase tracking-wider">{l}</div>
                      </div>
                    ))}
                  </div>
                  
                  {forecast.reasons?.length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {forecast.reasons.map((r, i) => (
                        <span key={i} className="bg-amber-50 text-amber-700 border border-amber-200 font-medium text-xs px-3 py-1.5 rounded-lg shadow-sm">
                          {r}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {match?.matched?.length > 0 && (
                <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-6 lg:p-8">
                  <h2 className="text-xl font-bold text-slate-900 mb-2">Ranked Donor Shortlist</h2>
                  <p className="text-sm font-medium text-slate-500 mb-6">
                    Compatibility + eligibility, scored by proximity, willingness, and fairness.
                  </p>
                  
                  <div className="space-y-3">
                    {match.matched.map((d, i) => {
                      const cc = d.p_churn > 0.6 ? 'text-red-600' : d.p_churn > 0.3 ? 'text-amber-600' : 'text-green-600';
                      return (
                        <div key={d.donor_id} className={`rounded-xl border p-4 transition-all ${
                          d.demoted_for_fairness 
                            ? 'border-orange-200 bg-orange-50/50' 
                            : 'border-slate-100 bg-slate-50/50 hover:bg-slate-50 hover:border-slate-200'
                        }`}>
                          <div className="flex flex-wrap items-center gap-3 mb-3">
                            <span className="text-xs font-black text-white bg-slate-900 shadow-md shadow-slate-900/20 rounded-full w-6 h-6 flex items-center justify-center shrink-0">
                              {i + 1}
                            </span>
                            <span className="font-mono text-xs font-semibold text-slate-600 truncate bg-white px-2 py-1 rounded border border-slate-200">
                              {d.donor_id?.slice(0, 12)}…
                            </span>
                            {d.blood_group && (
                              <span className="text-[10px] bg-red-100 text-red-700 px-2 py-1 rounded-md font-bold border border-red-200">
                                {d.blood_group}
                              </span>
                            )}
                            <div className="ml-auto flex items-center gap-2">
                              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Score</span>
                              <span className="text-base font-black text-slate-900">{d.score}</span>
                            </div>
                          </div>
                          
                          <div className="flex gap-4 sm:gap-6 text-xs font-medium text-slate-600 flex-wrap bg-white p-3 rounded-lg border border-slate-100">
                            <span>Churn Risk: <span className={`font-bold ${cc}`}>{Math.round(d.p_churn * 100)}%</span></span>
                            <span className="text-slate-300">•</span>
                            <span>Distance: <span className="font-bold text-slate-900">{d.distance_km} km</span></span>
                            <span className="text-slate-300">•</span>
                            <span>Past Calls: <span className="font-bold text-slate-900">{d.total_calls}</span></span>
                            {d.demoted_for_fairness && (
                              <span className="text-orange-600 font-bold bg-orange-100 px-2 py-0.5 rounded ml-auto">
                                ⚠ Over-asked (fairness cap)
                              </span>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
