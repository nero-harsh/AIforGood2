import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import MainLayout from './layouts/MainLayout';
import AuthLayout from './layouts/AuthLayout';
import CommandCenter from './pages/CommandCenter';
import VolunteerLogin from './pages/VolunteerLogin';
import Bridges from './pages/Bridges';
import MLModel from './pages/MLModel';
import Analytics from './pages/Analytics';
import Directory from './pages/Directory';
import './index.css';

// Simple Auth Guard
function ProtectedRoute({ children }) {
  const isAuthenticated = localStorage.getItem('saarathi_auth') === 'true';
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Main Application Routes (Protected) */}
        <Route 
          path="/" 
          element={
            <ProtectedRoute>
              <MainLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<CommandCenter />} />
          <Route path="directory" element={<Directory />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="bridges" element={<Bridges />} />
          <Route path="ml" element={<MLModel />} />
        </Route>

        {/* Authentication Routes */}
        <Route path="/login" element={<AuthLayout />}>
          <Route index element={<VolunteerLogin />} />
        </Route>

        {/* Fallback */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
