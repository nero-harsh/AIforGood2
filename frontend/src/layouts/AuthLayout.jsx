import { Droplets } from 'lucide-react';
import { Link, Outlet } from 'react-router-dom';

export default function AuthLayout() {
  return (
    <div className="min-h-screen bg-slate-50 flex flex-col font-sans selection:bg-red-100 selection:text-red-900">
      {/* Minimal Header */}
      <header className="p-6 absolute top-0 left-0 w-full z-10 flex justify-between items-center">
        <Link to="/" className="flex items-center gap-2.5 group">
          <div className="bg-white shadow-sm text-red-600 p-2 rounded-xl group-hover:scale-105 transition-transform">
            <Droplets className="w-6 h-6 fill-current" />
          </div>
          <div>
            <div className="font-bold text-lg text-slate-900 leading-none tracking-tight">Saarathi</div>
          </div>
        </Link>
        <div className="text-sm font-medium text-slate-500">
          Blood Warriors
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 flex items-center justify-center p-6 relative z-0">
        <Outlet />
      </main>
      
      {/* Decorative Background Blob */}
      <div className="absolute top-0 right-0 -z-10 w-[600px] h-[600px] bg-red-50 rounded-full blur-3xl opacity-50 transform translate-x-1/2 -translate-y-1/2" />
      <div className="absolute bottom-0 left-0 -z-10 w-[400px] h-[400px] bg-blue-50 rounded-full blur-3xl opacity-50 transform -translate-x-1/2 translate-y-1/2" />
    </div>
  );
}
