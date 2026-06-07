export default function StatChip({ label, value, color = 'text-slate-900', sublabel }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5 min-w-[140px] flex-1 hover:shadow-md transition-shadow">
      <div className={`text-3xl font-black tabular-nums tracking-tight ${color}`}>{value}</div>
      <div className="text-xs font-bold text-slate-500 uppercase tracking-wider mt-1">{label}</div>
      {sublabel && <div className="text-[11px] font-medium text-slate-400 mt-1">{sublabel}</div>}
    </div>
  );
}
