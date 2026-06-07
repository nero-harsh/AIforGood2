export default function Badge({ label, variant = 'default', pulse = false }) {
  const styles = {
    default: 'bg-slate-100 text-slate-600 border border-slate-200/60',
    triage:  'bg-red-50 text-red-700 border border-red-200',
    done:    'bg-green-50 text-green-700 border border-green-200',
    pulse:   'bg-red-600 text-white shadow-sm shadow-red-600/20',
  };

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${styles[variant]} ${pulse ? 'animate-pulse' : ''}`}>
      {label}
    </span>
  );
}
