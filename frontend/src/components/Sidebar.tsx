import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  Compass,
  TrendingDown,
  Cpu,
  CheckCircle2,
  HeartPulse,
  ShieldAlert,
} from 'lucide-react';
import { useAuth } from '../auth/AuthContext';
import { UserRole } from '../types/auth';

interface SidebarProps {
  isOpen?: boolean;
  onClose?: () => void;
}

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ size?: number; style?: React.CSSProperties }>;
  description: string;
  allowedRoles?: UserRole[];
  badge?: string;
}

const NAV_ITEMS: NavItem[] = [
  {
    to: '/exploration',
    label: 'EXPLORATION PROSPECTIVITY',
    icon: Compass,
    description: '500m GeoJSON Grid & Spatial Scoring',
    badge: 'GIS ML',
  },
  {
    to: '/production',
    label: 'PRODUCTION SHORTFALL',
    icon: TrendingDown,
    description: 'XGBoost Risk & SHAP Attributions',
    badge: 'FORECAST',
  },
  {
    to: '/scenarios',
    label: 'WHAT-IF SIMULATION',
    icon: Cpu,
    description: 'Recovery Sandbox & DGMS Lock',
    allowedRoles: ['planner', 'operations_manager', 'admin'],
    badge: 'SANDBOX',
  },
  {
    to: '/recommendations',
    label: 'PRESCRIPTIVE ACTIONS',
    icon: CheckCircle2,
    description: 'Human-in-the-Loop Governance',
    badge: 'DECISION',
  },
  {
    to: '/data-health',
    label: 'DATA HEALTH & INGESTION',
    icon: HeartPulse,
    description: 'Telemetry, Redis Cache & Multi-Modal',
    badge: 'OPS',
  },
];

export const Sidebar: React.FC<SidebarProps> = ({ isOpen = true, onClose }) => {
  const { hasRole } = useAuth();

  return (
    <aside
      className={`app-sidebar ${isOpen ? 'open' : ''}`}
      style={{
        width: '260px',
        backgroundColor: 'var(--surface)',
        borderRight: '1px solid var(--hairline)',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        flexShrink: 0,
        height: 'calc(100vh - 60px)',
        position: 'sticky',
        top: '60px',
      }}
    >
      {/* Navigation Links */}
      <div style={{ padding: '1rem 0.75rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
        <div
          style={{
            padding: '0 0.5rem 0.5rem 0.5rem',
            fontSize: '0.6875rem',
            fontFamily: 'var(--font-mono)',
            color: 'var(--paper-muted)',
            letterSpacing: '0.05em',
            textTransform: 'uppercase',
          }}
        >
          OPERATIONAL MODULES
        </div>

        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isAllowed = !item.allowedRoles || hasRole(item.allowedRoles);

          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={onClose}
              className={({ isActive }) =>
                `sidebar-nav-link ${isActive ? 'active' : ''} ${!isAllowed ? 'restricted' : ''}`
              }
              style={({ isActive }) => ({
                display: 'flex',
                alignItems: 'center',
                gap: '0.75rem',
                padding: '0.625rem 0.75rem',
                borderRadius: '4px',
                color: isActive ? 'var(--paper)' : 'var(--paper-dim)',
                backgroundColor: isActive ? 'var(--surface-2)' : 'transparent',
                borderLeft: isActive ? '3px solid var(--rust)' : '3px solid transparent',
                textDecoration: 'none',
                transition: 'all 0.15s ease',
                opacity: isAllowed ? 1 : 0.45,
                pointerEvents: isAllowed ? 'auto' : 'auto', // let them click so protected route surfaces the explanation
              })}
            >
              <Icon
                size={18}
                style={{
                  color: 'inherit',
                  flexShrink: 0,
                }}
              />
              <div style={{ flex: 1, minWidth: 0 }}>
                <div
                  style={{
                    fontSize: '0.75rem',
                    fontFamily: 'var(--font-mono)',
                    fontWeight: 600,
                    letterSpacing: '0.02em',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                  }}
                >
                  <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {item.label}
                  </span>
                  {item.badge && (
                    <span
                      style={{
                        fontSize: '0.5625rem',
                        padding: '0.125rem 0.3125rem',
                        backgroundColor: 'var(--surface-3)',
                        borderRadius: '2px',
                        color: 'var(--paper-muted)',
                      }}
                    >
                      {item.badge}
                    </span>
                  )}
                </div>
                <div
                  style={{
                    fontSize: '0.6875rem',
                    color: 'var(--paper-muted)',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                    marginTop: '0.125rem',
                  }}
                >
                  {item.description}
                </div>
              </div>
            </NavLink>
          );
        })}
      </div>

      {/* Statutory Compliance Footer */}
      <div
        style={{
          padding: '1rem',
          borderTop: '1px solid var(--hairline)',
          backgroundColor: 'var(--surface-2)',
          display: 'flex',
          flexDirection: 'column',
          gap: '0.5rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
          <ShieldAlert size={14} style={{ color: 'var(--risk-critical)' }} />
          <span
            style={{
              fontSize: '0.6875rem',
              fontFamily: 'var(--font-mono)',
              fontWeight: 700,
              color: 'var(--paper)',
            }}
          >
            DGMS SAFETY LOCK ACTIVE
          </span>
        </div>
        <p
          style={{
            margin: 0,
            fontSize: '0.625rem',
            color: 'var(--paper-muted)',
            lineHeight: 1.3,
          }}
        >
          Compliance with Mines Act 1952 & Regulation 155. Automated blast modifications locked.
        </p>
        <div
          style={{
            fontSize: '0.5625rem',
            fontFamily: 'var(--font-mono)',
            color: 'var(--paper-dim)',
            display: 'flex',
            justifyContent: 'space-between',
            marginTop: '0.25rem',
          }}
        >
          <span>BALAGHAT MINE #09</span>
          <span>v1.0.0-PROD</span>
        </div>
      </div>
    </aside>
  );
};
