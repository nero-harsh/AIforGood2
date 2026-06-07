import { Droplets, LogOut } from 'lucide-react';
import { Link, useLocation, useNavigate } from 'react-router-dom';

export default function TopBar({ autonomy, onAutonomy, onSimulate, simulating, onReset, simDone, stats }) {
  const location = useLocation();
  const navigate = useNavigate();
  const tab = location.pathname.split('/')[1] || 'cockpit';

  const handleLogout = () => {
    localStorage.removeItem('saarathi_auth');
    navigate('/login');
  };

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-50 shadow-sm transition-all">
      <div className="max-w-[1400px] mx-auto px-5">
        {/* Row 1: brand + nav + cost */}
        <div className="flex items-center gap-6 py-3 border-b border-slate-100">
          <Link to="/" className="flex items-center gap-3 shrink-0 group">
            <div className="bg-red-50 text-red-600 p-2 rounded-xl group-hover:bg-red-100 transition-colors">
              <Droplets className="w-5 h-5 fill-current" />
            </div>
            <div>
              <div className="font-bold text-sm text-slate-900 leading-tight tracking-tight">Saarathi</div>
              <div className="text-[10px] font-medium text-slate-500 leading-tight tracking-wide">BLOOD WARRIORS</div>
            </div>
          </Link>

          <nav className="flex gap-1 ml-4" aria-label="Main navigation">
            {[
              ['cockpit', 'Command Center', '/'],
              ['directory', 'Directory', '/directory'],
              ['analytics', 'Analytics', '/analytics'],
              ['bridges', 'Bridges', '/bridges'],
              ['ml', 'ML Model', '/ml']
            ].map(([id, label, path]) => {
              const isActive = tab === id || (id === 'cockpit' && tab === '');
              return (
                <Link
                  key={id}
                  to={path}
                  aria-current={isActive ? 'page' : undefined}
                  className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                    isActive 
                      ? 'bg-slate-900 text-white shadow-md' 
                      : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                  }`}
                >
                  {label}
                </Link>
              );
            })}
          </nav>

          <div className="flex-1" />

          {stats && (
            <div className="hidden sm:flex items-center gap-1.5 text-xs text-slate-600 bg-slate-50 rounded-lg px-3 py-1.5 border border-slate-200">
              <span className="text-green-600 font-bold">${(stats.ai_cost_usd ?? 0).toFixed(4)}</span>
              <span className="text-slate-300 mx-1">·</span>
              <span className="text-green-600 font-bold">{stats.pct_no_llm ?? 99}%</span>
              <span className="ml-1 text-slate-500 font-medium">no-LLM</span>
            </div>
          )}
          
          <button 
            onClick={handleLogout}
            className="p-2 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors ml-2"
            title="Logout"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>

        {/* Row 2: autonomy + simulate */}
        <div className="flex items-center gap-3 py-2.5">
          <div className="flex items-center gap-3">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wide shrink-0">Autonomy</span>
            <div className="flex gap-1 bg-slate-100 rounded-lg p-1 border border-slate-200 shadow-inner">
              {['auto', 'approve', 'manual'].map(m => (
                <button
                  key={m}
                  onClick={() => onAutonomy?.(m)}
                  aria-pressed={autonomy === m}
                  className={`px-4 py-1.5 rounded-md text-xs font-semibold capitalize transition-all ${
                    autonomy === m 
                      ? 'bg-white text-slate-900 shadow-sm border border-slate-200/60' 
                      : 'text-slate-500 hover:text-slate-700 hover:bg-slate-200/50'
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          <div className="flex-1" />

          <div className="flex items-center gap-3">
            {simDone && !simulating && (
              <button
                onClick={onReset}
                className="px-4 py-2 rounded-lg text-xs font-semibold bg-white border border-slate-200 hover:bg-slate-50 text-slate-600 transition-colors"
              >
                Clear results
              </button>
            )}
            <button
              onClick={onSimulate}
              disabled={simulating}
              aria-busy={simulating}
              className={`px-5 py-2 rounded-lg text-xs font-bold transition-all disabled:opacity-60 disabled:cursor-not-allowed flex items-center gap-2 shadow-sm ${
                simulating
                  ? 'bg-blue-50 text-blue-600 border border-blue-200 cursor-wait'
                  : 'bg-blue-600 hover:bg-blue-700 text-white shadow-blue-600/20 hover:shadow-blue-600/40'
              }`}
            >
              {simulating ? (
                <>
                  <span className="inline-block w-3.5 h-3.5 border-2 border-blue-300 border-t-blue-600 rounded-full animate-spin" />
                  Simulating day…
                </>
              ) : (
                <>▶ Simulate Day</>
              )}
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
