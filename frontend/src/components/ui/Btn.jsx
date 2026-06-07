export default function Btn({ onClick, children, variant = 'primary', disabled = false, size = 'sm' }) {
  const base = 'inline-flex items-center gap-1.5 font-bold rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed focus:outline-none focus:ring-2 focus:ring-offset-2';
  const sizes = { sm: 'px-3.5 py-1.5 text-xs', md: 'px-4 py-2.5 text-sm' };
  
  const variants = {
    primary:   'bg-red-600 hover:bg-red-700 text-white focus:ring-red-500 shadow-sm shadow-red-600/20 hover:shadow-red-600/40',
    secondary: 'bg-slate-900 hover:bg-slate-800 text-white focus:ring-slate-900 shadow-sm shadow-slate-900/20 hover:shadow-slate-900/40',
    outline:   'border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 focus:ring-slate-200 shadow-sm',
    warning:   'bg-amber-100 hover:bg-amber-200 text-amber-800 border border-amber-200 focus:ring-amber-400',
    ghost:     'text-slate-600 hover:bg-slate-100 focus:ring-slate-200',
    success:   'bg-green-600 hover:bg-green-700 text-white focus:ring-green-500 shadow-sm shadow-green-600/20',
    danger:    'bg-red-50 hover:bg-red-100 text-red-700 border border-red-100 focus:ring-red-200',
  };

  return (
    <button onClick={onClick} disabled={disabled} className={`${base} ${sizes[size]} ${variants[variant]}`}>
      {children}
    </button>
  );
}
