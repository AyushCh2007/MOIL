import React, { useState } from 'react';
import { Routes, Route, Navigate, Outlet } from 'react-router-dom';
import { Navbar } from './components/Navbar';
import { Sidebar } from './components/Sidebar';
import { ProtectedRoute } from './auth/ProtectedRoute';
import { Login } from './pages/Login';
import { Exploration } from './pages/Exploration';
import { Production } from './pages/Production';
import { Scenarios } from './pages/Scenarios';
import { Recommendations } from './pages/Recommendations';
import { DataHealth } from './pages/DataHealth';

const AppLayout: React.FC = () => {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        minHeight: '100vh',
        backgroundColor: 'var(--ore-black)',
        color: 'var(--paper)',
      }}
    >
      <Navbar
        onToggleSidebar={() => setIsSidebarOpen(!isSidebarOpen)}
        isSidebarOpen={isSidebarOpen}
      />

      <div style={{ display: 'flex', flex: 1, minHeight: 0 }}>
        <Sidebar
          isOpen={isSidebarOpen}
          onClose={() => setIsSidebarOpen(false)}
        />

        <main
          style={{
            flex: 1,
            overflowY: 'auto',
            minWidth: 0,
            display: 'flex',
            flexDirection: 'column',
          }}
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/exploration" replace />} />
        <Route
          path="exploration"
          element={
            <ProtectedRoute allowedRoles={['admin', 'geologist', 'viewer']}>
              <Exploration />
            </ProtectedRoute>
          }
        />
        <Route
          path="production"
          element={
            <ProtectedRoute allowedRoles={['admin', 'planner', 'operations_manager', 'viewer']}>
              <Production />
            </ProtectedRoute>
          }
        />
        <Route
          path="scenarios"
          element={
            <ProtectedRoute allowedRoles={['admin', 'planner', 'operations_manager']}>
              <Scenarios />
            </ProtectedRoute>
          }
        />
        <Route
          path="recommendations"
          element={
            <ProtectedRoute allowedRoles={['admin', 'planner', 'operations_manager', 'viewer']}>
              <Recommendations />
            </ProtectedRoute>
          }
        />
        <Route
          path="data-health"
          element={
            <ProtectedRoute allowedRoles={['admin', 'geologist', 'planner', 'operations_manager', 'viewer']}>
              <DataHealth />
            </ProtectedRoute>
          }
        />
      </Route>

      <Route path="*" element={<Navigate to="/exploration" replace />} />
    </Routes>
  );
};

export default App;
