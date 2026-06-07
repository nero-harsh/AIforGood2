import { Outlet } from 'react-router-dom';
import TopBar from '../components/TopBar';
import { useState } from 'react';
import useFetch from '../hooks/useFetch';

export default function MainLayout() {
  const [autonomy, setAutonomy] = useState('approve');
  const [simulating, setSimulating] = useState(false);
  const [simResult, setSimResult] = useState(null);
  
  const API = '/api';
  const { data: stats, refetch: refetchStats } = useFetch(`${API}/stats`, 30000);

  const handleAutonomyChange = async (mode) => {
    setAutonomy(mode);
    try {
      // Fetch active needs
      const res = await fetch(`${API}/needs`);
      const needs = await res.json();
      
      // Update autonomy_mode for all needs silently
      const promises = needs.map(n => 
        fetch(`${API}/needs/${n.need_id}/autonomy`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ mode })
        })
      );
      await Promise.all(promises);
    } catch (e) {
      console.error('Failed to update autonomy mode globally:', e);
    }
  };

  const handleSimulate = async () => {
    setSimulating(true);
    try {
      const res = await fetch(`${API}/sim/day`, { method: 'POST' });
      const data = await res.json();
      if(!res.ok) throw new Error(data.message || res.statusText);
      setSimResult(data);
      refetchStats();
    } catch (e) {
      alert('Simulate failed: ' + e.message);
    } finally {
      setSimulating(false);
    }
  };

  const handleReset = () => setSimResult(null);

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col font-sans selection:bg-red-100 selection:text-red-900">
      <TopBar
        autonomy={autonomy} onAutonomy={handleAutonomyChange}
        onSimulate={handleSimulate} simulating={simulating}
        onReset={handleReset} simDone={!!simResult}
        stats={stats}
      />

      <main className="flex-1 max-w-[1400px] mx-auto w-full px-5 py-6">
        <Outlet context={{ autonomy, simResult, stats, refetchStats, handleReset }} />
      </main>

      <footer className="bg-white border-t border-slate-200 text-slate-500 text-[11px] font-medium text-center py-6 mt-auto">
        <div className="flex items-center justify-center gap-2 mb-1">
          <span className="font-bold text-slate-700">Saarathi</span>
          <span className="text-slate-300">•</span>
          <span>Blood Warriors NGO</span>
          <span className="text-slate-300">•</span>
          <span>AI for Good 2.0</span>
        </div>
        <div className="text-slate-400">
          <span>Privacy by design • DPDP-aware •</span>{' '}
          <span className="italic">All conversations labelled simulated throughout.</span>
        </div>
      </footer>
    </div>
  );
}
