import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import { Shield, ArrowRight, AlertCircle } from 'lucide-react';

export default function VolunteerLogin() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const navigate = useNavigate();

  useEffect(() => {
    // If already logged in, redirect to command center
    if (localStorage.getItem('saarathi_auth') === 'true') {
      navigate('/', { replace: true });
    }
  }, [navigate]);

  const handleLogin = (e) => {
    e.preventDefault();
    setError('');
    
    // Custom test auth logic
    if (email === 'admin@bloodwarriors.in' && password === 'admin123') {
      localStorage.setItem('saarathi_auth', 'true');
      navigate('/', { replace: true });
    } else {
      setError('Invalid email or password. Use admin@bloodwarriors.in / admin123 for testing.');
    }
  };

  return (
    <div className="w-full max-w-md bg-white rounded-2xl shadow-xl border border-slate-100 overflow-hidden">
      <div className="p-8">
        <motion.div 
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex flex-col items-center text-center mb-8"
        >
          <div className="bg-slate-100 p-3 rounded-full mb-4">
            <Shield className="w-8 h-8 text-slate-700" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight mb-2">Volunteer Command</h1>
          <p className="text-sm text-slate-500">Access the Saarathi Command Center to coordinate blood requests.</p>
        </motion.div>

        {error && (
          <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg flex items-start gap-2 text-sm text-red-700 font-medium">
            <AlertCircle className="w-5 h-5 shrink-0" />
            <p>{error}</p>
          </div>
        )}

        <form className="space-y-4" onSubmit={handleLogin}>
          <div>
            <label htmlFor="email" className="block text-sm font-semibold text-slate-700 mb-1.5">Email Address</label>
            <input 
              id="email"
              type="email"
              className="w-full px-4 py-2.5 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-slate-900/20 focus:border-slate-900 transition-all text-slate-900 placeholder:text-slate-400"
              placeholder="admin@bloodwarriors.in"
              value={email}
              onChange={e => setEmail(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="password" className="block text-sm font-semibold text-slate-700 mb-1.5">Password</label>
            <input 
              id="password"
              type="password"
              className="w-full px-4 py-2.5 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-slate-900/20 focus:border-slate-900 transition-all text-slate-900 placeholder:text-slate-400"
              placeholder="••••••••"
              value={password}
              onChange={e => setPassword(e.target.value)}
            />
          </div>

          <div className="pt-2">
            <button type="submit" className="w-full flex items-center justify-center gap-2 bg-slate-900 hover:bg-slate-800 text-white font-bold py-2.5 px-4 rounded-lg transition-all shadow-sm shadow-slate-900/20 hover:shadow-slate-900/40">
              Sign In <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </form>

        <div className="mt-8 text-center text-[11px] text-slate-400">
          <p>Admin and Volunteer access requires prior authorization.</p>
        </div>
      </div>
      <div className="bg-slate-50 p-4 text-center border-t border-slate-100">
        <span className="text-xs text-slate-500 font-medium">Test Credentials: admin@bloodwarriors.in / admin123</span>
      </div>
    </div>
  );
}
