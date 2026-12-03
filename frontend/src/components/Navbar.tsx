import React, { useState } from 'react';
import { useAuth } from '../auth/AuthContext';
import {
  User,
  LogOut,
  ChevronDown,
  Menu,
  X,
  RefreshCw,
} from 'lucide-react';
import { UserRole } from '../types/auth';

interface NavbarProps {
  onToggleSidebar?: () => void;
  isSidebarOpen?: boolean;
}

const ROLE_COLORS: Record<UserRole, { bg: string; text: string; border: string }> = {
  admin: { bg: 'rgba(168, 60, 50, 0.2)', text: '#F87171', border: '#A83C32' },
  geologist: { bg: 'rgba(62, 107, 99, 0.2)', text: '#68B3A6', border: '#3E6B63' },
  planner: { bg: 'rgba(217, 164, 65, 0.2)', text: '#F2C15E', border: '#D9A441' },
  operations_manager: { bg: 'rgba(181, 101, 45, 0.2)', text: '#E5975A', border: '#B5652D' },
  viewer: { bg: 'rgba(140, 130, 120, 0.2)', text: '#EDE7DD', border: 'var(--hairline)' },
};

export const Navbar: React.FC<NavbarProps> = ({ onToggleSidebar, isSidebarOpen }) => {
  const { user, role, logout, loginAsDemo } = useAuth();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [isSwitching, setIsSwitching] = useState(false);

  const roleStyle = role ? ROLE_COLORS[role] : ROLE_COLORS.viewer;

  const handleRoleSwitch = async (demoUsername: string) => {
    setIsSwitching(true);
    setDropdownOpen(false);
    try {
      await loginAsDemo(demoUsername);
    } finally {
      setIsSwitching(false);
    }
  };

  return (
    <header
      style={{
        height: '60px',
        backgroundColor: 'var(--surface)',
        borderBottom: '1px solid var(--hairline)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0 1.25rem',
        position: 'sticky',
        top: 0,
        zIndex: 1000,
      }}
    >
      {/* Left: Brand and Sidebar toggle */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
        {onToggleSidebar && (
          <button
            onClick={onToggleSidebar}
            className="mobile-only-btn"
            style={{
              backgroundColor: 'transparent',
              border: 'none',
              color: 'var(--paper)',
              cursor: 'pointer',
              padding: '0.25rem',
              display: 'flex',
              alignItems: 'center',
            }}
            title="Toggle Navigation Menu"
          >
            {isSidebarOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        )}

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              width: '32px',
              height: '32px',
              backgroundColor: 'var(--surface-2)',
              border: '1px solid var(--rust)',
              borderRadius: '4px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--rust)',
              fontWeight: 800,
              fontFamily: 'var(--font-mono)',
              fontSize: '1rem',
            }}
          >
            M
          </div>
          <div>
            <div
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '0.875rem',
                fontWeight: 700,
                color: 'var(--paper)',
                letterSpacing: '0.05em',
                lineHeight: 1.1,
              }}
            >
              LITHOVISION
            </div>
            <div
              style={{
                fontSize: '0.6875rem',
                color: 'var(--paper-dim)',
                fontFamily: 'var(--font-mono)',
              }}
            >
              Balaghat Manganese Ore Belt (M.P.) • SIH26009
            </div>
          </div>
        </div>
      </div>

      {/* Right: Operational Status & RBAC Role Switcher */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
        {/* System telemetry indicator */}
        <div
          className="desktop-status-pill"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            backgroundColor: 'var(--surface-2)',
            border: '1px solid var(--hairline)',
            padding: '0.25rem 0.625rem',
            borderRadius: '3px',
            fontSize: '0.6875rem',
            fontFamily: 'var(--font-mono)',
            color: 'var(--paper-dim)',
          }}
        >
          <span
            style={{
              width: '7px',
              height: '7px',
              borderRadius: '50%',
              backgroundColor: '#5C8A6B',
              boxShadow: '0 0 6px #5C8A6B',
              display: 'inline-block',
            }}
          />
          <span>CORE ENGINE: LIVE</span>
        </div>

        {/* User Profile & Demo Switcher Dropdown */}
        {user && (
          <div style={{ position: 'relative' }}>
            <button
              onClick={() => setDropdownOpen(!dropdownOpen)}
              disabled={isSwitching}
              style={{
                backgroundColor: 'var(--surface-2)',
                border: `1px solid ${roleStyle.border}`,
                borderRadius: '4px',
                padding: '0.375rem 0.75rem',
                display: 'flex',
                alignItems: 'center',
                gap: '0.625rem',
                cursor: 'pointer',
                color: 'var(--paper)',
                transition: 'all 0.2s',
              }}
            >
              <div
                style={{
                  width: '24px',
                  height: '24px',
                  borderRadius: '3px',
                  backgroundColor: roleStyle.bg,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: roleStyle.text,
                }}
              >
                <User size={14} />
              </div>

              <div style={{ textAlign: 'left', lineHeight: 1.2 }}>
                <div style={{ fontSize: '0.8125rem', fontWeight: 600 }}>
                  {user.full_name || user.username}
                </div>
                <div
                  style={{
                    fontSize: '0.625rem',
                    fontFamily: 'var(--font-mono)',
                    color: roleStyle.text,
                    fontWeight: 700,
                    textTransform: 'uppercase',
                  }}
                >
                  {user.role.replace('_', ' ')}
                </div>
              </div>

              {isSwitching ? (
                <RefreshCw size={14} className="spin-animation" style={{ color: 'var(--rust)' }} />
              ) : (
                <ChevronDown size={14} style={{ color: 'var(--paper-dim)' }} />
              )}
            </button>

            {dropdownOpen && (
              <div
                style={{
                  position: 'absolute',
                  top: 'calc(100% + 6px)',
                  right: 0,
                  width: '280px',
                  backgroundColor: 'var(--surface)',
                  border: '1px solid var(--hairline)',
                  borderRadius: '4px',
                  boxShadow: '0 8px 30px rgba(0, 0, 0, 0.7)',
                  zIndex: 2000,
                  overflow: 'hidden',
                }}
              >
                <div
                  style={{
                    padding: '0.75rem 1rem',
                    borderBottom: '1px solid var(--hairline)',
                    backgroundColor: 'var(--surface-2)',
                  }}
                >
                  <div style={{ fontSize: '0.6875rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-dim)' }}>
                    ROLE-BASED DEMO SWITCHER
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--paper-muted)', marginTop: '0.25rem' }}>
                    Select an operational identity to test RBAC gates
                  </div>
                </div>

                <div style={{ padding: '0.375rem' }}>
                  <button
                    onClick={() => handleRoleSwitch('admin_user')}
                    style={dropdownItemStyle(role === 'admin')}
                  >
                    <span style={{ fontWeight: 600, color: ROLE_COLORS.admin.text }}>System Admin</span>
                    <span style={{ fontSize: '0.6875rem', color: 'var(--paper-dim)' }}>Full unrestricted access</span>
                  </button>

                  <button
                    onClick={() => handleRoleSwitch('geologist_user')}
                    style={dropdownItemStyle(role === 'geologist')}
                  >
                    <span style={{ fontWeight: 600, color: ROLE_COLORS.geologist.text }}>Lead Geologist</span>
                    <span style={{ fontSize: '0.6875rem', color: 'var(--paper-dim)' }}>Prospectivity & Geo-Ingestion</span>
                  </button>

                  <button
                    onClick={() => handleRoleSwitch('planner_user')}
                    style={dropdownItemStyle(role === 'planner')}
                  >
                    <span style={{ fontWeight: 600, color: ROLE_COLORS.planner.text }}>Mine Planner</span>
                    <span style={{ fontSize: '0.6875rem', color: 'var(--paper-dim)' }}>Shortfall, What-If & Retraining</span>
                  </button>

                  <button
                    onClick={() => handleRoleSwitch('ops_mgr')}
                    style={dropdownItemStyle(role === 'operations_manager')}
                  >
                    <span style={{ fontWeight: 600, color: ROLE_COLORS.operations_manager.text }}>Operations Manager</span>
                    <span style={{ fontSize: '0.6875rem', color: 'var(--paper-dim)' }}>Prescriptive Action Approvals</span>
                  </button>

                  <button
                    onClick={() => handleRoleSwitch('viewer_user')}
                    style={dropdownItemStyle(role === 'viewer')}
                  >
                    <span style={{ fontWeight: 600, color: ROLE_COLORS.viewer.text }}>Stakeholder / Viewer</span>
                    <span style={{ fontSize: '0.6875rem', color: 'var(--paper-dim)' }}>Read-only dashboards</span>
                  </button>
                </div>

                <div
                  style={{
                    padding: '0.5rem',
                    borderTop: '1px solid var(--hairline)',
                    backgroundColor: 'var(--surface-2)',
                  }}
                >
                  <button
                    onClick={() => {
                      setDropdownOpen(false);
                      logout();
                    }}
                    style={{
                      width: '100%',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.5rem',
                      padding: '0.5rem 0.75rem',
                      backgroundColor: 'transparent',
                      border: 'none',
                      borderRadius: '3px',
                      color: 'var(--risk-critical)',
                      fontSize: '0.8125rem',
                      fontFamily: 'var(--font-mono)',
                      fontWeight: 600,
                      cursor: 'pointer',
                      transition: 'background-color 0.2s',
                    }}
                    onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = 'rgba(168, 60, 50, 0.15)')}
                    onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = 'transparent')}
                  >
                    <LogOut size={14} />
                    <span>TERMINATE SESSION (LOGOUT)</span>
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </header>
  );
};

const dropdownItemStyle = (isActive: boolean): React.CSSProperties => ({
  width: '100%',
  textAlign: 'left',
  padding: '0.5rem 0.75rem',
  backgroundColor: isActive ? 'var(--surface-3)' : 'transparent',
  border: 'none',
  borderRadius: '3px',
  cursor: 'pointer',
  display: 'flex',
  flexDirection: 'column',
  gap: '0.125rem',
  transition: 'background-color 0.15s ease',
  marginBottom: '0.125rem',
});
