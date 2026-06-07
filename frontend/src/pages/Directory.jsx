import { useState } from 'react';
import useFetch from '../hooks/useFetch';
import { STATE_COLOR } from '../utils/constants';
import Badge from '../components/ui/Badge';
import { Search, User, Droplet, Clock, AlertCircle } from 'lucide-react';

export default function Directory() {
  const [tab, setTab] = useState('patients');
  const [search, setSearch] = useState('');
  
  const { data: needs, loading: needsLoading } = useFetch(`/api/needs`);
  const { data: donors, loading: donorsLoading } = useFetch(`/api/donor-profiles`);

  const filteredNeeds = needs?.filter(n => 
    n.patient_name?.toLowerCase().includes(search.toLowerCase()) || 
    n.blood_group?.toLowerCase().includes(search.toLowerCase()) ||
    n.hospital_name?.toLowerCase().includes(search.toLowerCase())
  ) || [];

  const filteredDonors = donors?.filter(d => 
    (d.donor_id && d.donor_id.toLowerCase().includes(search.toLowerCase())) || 
    (d.phone && d.phone.includes(search)) || 
    (d.blood_group && d.blood_group.toLowerCase().includes(search.toLowerCase()))
  ) || [];

  return (
    <div className="space-y-6 max-w-[1400px] mx-auto pb-10 flex flex-col h-[calc(100vh-140px)] min-h-[600px]">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 shrink-0">
        <div>
          <h1 className="text-2xl font-black text-slate-900 mb-2">Unified Directory</h1>
          <p className="text-sm font-medium text-slate-500">
            Monitor and manage patient requirements and donor eligibility in one place.
          </p>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
          <input 
            type="text" 
            placeholder={`Search ${tab}...`}
            className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-slate-900/10 focus:border-slate-900 transition-all text-sm shadow-sm"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 pb-px shrink-0">
        {[
          { id: 'patients', label: 'Patients (Needs)' },
          { id: 'donors', label: 'Donor Database' }
        ].map(t => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`px-5 py-3 text-sm font-bold border-b-2 transition-colors ${
              tab === t.id 
                ? 'border-slate-900 text-slate-900' 
                : 'border-transparent text-slate-500 hover:text-slate-700 hover:border-slate-300'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Content Area */}
      <div className="flex-1 bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden flex flex-col">
        {tab === 'patients' && (
          <div className="overflow-x-auto flex-1">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-100">
                  <th className="px-6 py-4 text-xs font-bold text-slate-500 uppercase tracking-wider">Patient / Need</th>
                  <th className="px-6 py-4 text-xs font-bold text-slate-500 uppercase tracking-wider">Blood Group</th>
                  <th className="px-6 py-4 text-xs font-bold text-slate-500 uppercase tracking-wider">Hospital</th>
                  <th className="px-6 py-4 text-xs font-bold text-slate-500 uppercase tracking-wider">Status</th>
                  <th className="px-6 py-4 text-xs font-bold text-slate-500 uppercase tracking-wider text-right">Due Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {needsLoading ? (
                  <tr>
                    <td colSpan="5" className="px-6 py-12 text-center text-slate-400 text-sm font-medium">Loading patients...</td>
                  </tr>
                ) : filteredNeeds.length === 0 ? (
                  <tr>
                    <td colSpan="5" className="px-6 py-12 text-center text-slate-400 text-sm font-medium">No patients found.</td>
                  </tr>
                ) : (
                  filteredNeeds.map(n => {
                    const stCls = STATE_COLOR[n.state] || 'bg-slate-50 text-slate-600 border border-slate-100';
                    return (
                      <tr key={n.need_id} className="hover:bg-slate-50/50 transition-colors">
                        <td className="px-6 py-4">
                          <div className="flex items-center gap-3">
                            <div className="w-8 h-8 rounded-full bg-slate-100 flex items-center justify-center shrink-0">
                              <User className="w-4 h-4 text-slate-500" />
                            </div>
                            <div>
                              <div className="text-sm font-bold text-slate-900">{n.patient_name || 'Unknown Patient'}</div>
                              <div className="text-xs font-mono text-slate-500">{n.need_id.slice(0, 8)}</div>
                            </div>
                          </div>
                        </td>
                        <td className="px-6 py-4">
                          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-bold bg-red-50 text-red-600 border border-red-100">
                            <Droplet className="w-3.5 h-3.5" /> {n.blood_group || 'Any'}
                          </span>
                        </td>
                        <td className="px-6 py-4 text-sm text-slate-700 font-medium">
                          {n.hospital_name || 'Not specified'}
                        </td>
                        <td className="px-6 py-4">
                          <span className={`inline-flex items-center px-2.5 py-1 rounded-lg text-[11px] font-bold tracking-tight uppercase ${stCls}`}>
                            {n.state_label || n.state?.replace(/_/g, ' ')}
                          </span>
                        </td>
                        <td className="px-6 py-4 text-right">
                          <div className="flex items-center justify-end gap-1.5 text-sm font-medium text-slate-600">
                            <Clock className="w-4 h-4 text-slate-400" />
                            {n.due_date ? n.due_date.slice(0, 10) : '—'}
                          </div>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        )}

        {tab === 'donors' && (
          <div className="overflow-x-auto flex-1">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-100">
                  <th className="px-6 py-4 text-xs font-bold text-slate-500 uppercase tracking-wider">Donor Details</th>
                  <th className="px-6 py-4 text-xs font-bold text-slate-500 uppercase tracking-wider">Blood Group</th>
                  <th className="px-6 py-4 text-xs font-bold text-slate-500 uppercase tracking-wider">Eligibility</th>
                  <th className="px-6 py-4 text-xs font-bold text-slate-500 uppercase tracking-wider">Dates</th>
                  <th className="px-6 py-4 text-xs font-bold text-slate-500 uppercase tracking-wider text-right">Churn Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {donorsLoading ? (
                  <tr>
                    <td colSpan="5" className="px-6 py-12 text-center text-slate-400 text-sm font-medium">Loading donors...</td>
                  </tr>
                ) : filteredDonors.length === 0 ? (
                  <tr>
                    <td colSpan="5" className="px-6 py-12 text-center text-slate-400 text-sm font-medium">No donors found.</td>
                  </tr>
                ) : (
                  filteredDonors.map(d => (
                    <tr key={d.donor_id} className="hover:bg-slate-50/50 transition-colors">
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-blue-50 flex items-center justify-center shrink-0">
                            <User className="w-4 h-4 text-blue-600" />
                          </div>
                          <div>
                            <div className="text-sm font-bold text-slate-900">{d.phone || 'Unknown Phone'}</div>
                            <div className="text-xs font-mono text-slate-500">{d.donor_id?.slice(0, 8)}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-bold bg-red-50 text-red-600 border border-red-100">
                          <Droplet className="w-3.5 h-3.5" /> {d.blood_group || 'Any'}
                        </span>
                      </td>
                      <td className="px-6 py-4">
                        {d.is_eligible ? (
                          <Badge label="Eligible" variant="done" />
                        ) : (
                          <Badge label="Ineligible" variant="triage" />
                        )}
                      </td>
                      <td className="px-6 py-4">
                        <div className="text-xs text-slate-500">
                          <div className="mb-1"><span className="font-semibold text-slate-700">Last:</span> {d.last_donation_date?.slice(0,10) || 'None'}</div>
                          <div><span className="font-semibold text-slate-700">Next:</span> {d.next_eligible_date?.slice(0,10) || 'Now'}</div>
                        </div>
                      </td>
                      <td className="px-6 py-4 text-right">
                        <span className={`inline-flex items-center gap-1.5 text-xs font-bold px-2.5 py-1 rounded-lg ${
                          d.p_churn > 0.6 ? 'bg-red-50 text-red-700 border border-red-100' :
                          d.p_churn > 0.3 ? 'bg-amber-50 text-amber-700 border border-amber-100' :
                          'bg-green-50 text-green-700 border border-green-100'
                        }`}>
                          {d.p_churn > 0.6 && <AlertCircle className="w-3.5 h-3.5" />}
                          {d.p_churn > 0.6 ? 'HIGH' : d.p_churn > 0.3 ? 'MEDIUM' : 'LOW'}
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
