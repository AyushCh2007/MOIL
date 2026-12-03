import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from './AuthContext';
import { UserRole } from '../types/auth';
import { ShieldAlert, RefreshCw } from 'lucide-react';

interface ProtectedRouteProps {
  children: React.ReactNode;
  allowedRoles?: UserRole[];
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  children,
  allowedRoles,
}) => {
  const { isAuthenticated, isLoading, user, hasRole } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          backgroundColor: 'var(--ore-black)',
          color: 'var(--paper)',
          gap: '1rem',
        }}
      >
        <RefreshCw
          className="spin-animation"
          size={36}
          style={{ color: 'var(--rust)' }}
        />
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.875rem', color: 'var(--paper-dim)' }}>
          AUTHENTICATING OPERATIONAL CREDENTIALS...
        </div>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && !hasRole(allowedRoles)) {
    return (
      <div
        style={{
          padding: '2.5rem',
          maxWidth: '800px',
          margin: '4rem auto',
          backgroundColor: 'var(--surface)',
          border: '1px solid var(--risk-critical)',
          borderRadius: '4px',
          boxShadow: '0 8px 32px rgba(0,0,0,0.6)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '1.25rem' }}>
          <ShieldAlert size={32} style={{ color: 'var(--risk-critical)' }} />
          <div>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 600, color: 'var(--paper)' }}>
              ACCESS RESTRICTED: INSUFFICIENT OPERATIONAL PRIVILEGES
            </h2>
            <p style={{ fontSize: '0.875rem', color: 'var(--paper-dim)', marginTop: '0.25rem' }}>
              Your current role ({user.role.toUpperCase()}) does not possess authorization for this module.
            </p>
          </div>
        </div>

        <div
          style={{
            backgroundColor: 'var(--surface-2)',
            padding: '1rem',
            borderRadius: '4px',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.8125rem',
            color: 'var(--paper-muted)',
            marginBottom: '1.5rem',
            borderLeft: '3px solid var(--risk-critical)',
          }}
        >
          <div>REQUIRED ROLES: {allowedRoles.map((r) => r.toUpperCase()).join(', ')} (or ADMIN)</div>
          <div>CURRENT USER: {user.username} ({user.name})</div>
          <div>ACTIVE ROLE: {user.role.toUpperCase()}</div>
        </div>

        <div style={{ display: 'flex', gap: '1rem' }}>
          <button
            onClick={() => window.history.back()}
            style={{
              padding: '0.625rem 1.25rem',
              backgroundColor: 'var(--surface-3)',
              color: 'var(--paper)',
              border: '1px solid var(--hairline)',
              borderRadius: '3px',
              cursor: 'pointer',
              fontWeight: 500,
            }}
          >
            ← Return to Previous Page
          </button>
        </div>
      </div>
    );
  }

  return <>{children}</>;
};
