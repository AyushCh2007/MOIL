import React, { useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';
import { DEMO_ACCOUNTS } from '../auth/AuthContext';
import {
  Shield,
  Lock,
  User,
  ArrowRight,
  AlertCircle,
  Compass,
  TrendingDown,
  CheckCircle2,
  Database,
  Sparkles,
  ShieldAlert,
} from 'lucide-react';
import { UserRole } from '../types/auth';

const ROLE_ICONS: Record<UserRole, React.ComponentType<{ size?: number; style?: React.CSSProperties }>> = {
  admin: Shield,
  geologist: Compass,
  planner: TrendingDown,
  operations_manager: CheckCircle2,
  viewer: Database,
};

const ROLE_BORDER_COLORS: Record<UserRole, string> = {
  admin: '#A83C32',
  geologist: '#3E6B63',
  planner: '#D9A441',
  operations_manager: '#B5652D',
  viewer: 'var(--hairline)',
};

export const Login: React.FC = () => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const { login, loginAsDemo } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const from = (location.state as any)?.from?.pathname || '/exploration';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await login({ username, password });
      navigate(from, { replace: true });
    } catch (err: any) {
      setError(
        err.response?.data?.detail ||
          'Authentication failed. Please verify credentials or select a demo role below.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDemoSelect = async (demoUsername: string) => {
    setError(null);
    setIsSubmitting(true);
    try {
      await loginAsDemo(demoUsername);
      navigate(from, { replace: true });
    } catch (err: any) {
      setError('Unable to authenticate demo account. Please try manual login.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      style={{
        minHeight: '100vh',
        backgroundColor: 'var(--ore-black)',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        padding: '2rem 1.5rem',
      }}
    >
      {/* Top Bar Header */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          maxWidth: '1200px',
          margin: '0 auto',
          width: '100%',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              width: '36px',
              height: '36px',
              backgroundColor: 'var(--surface-2)',
              border: '1px solid var(--rust)',
              borderRadius: '4px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--rust)',
              fontWeight: 800,
              fontFamily: 'var(--font-mono)',
              fontSize: '1.125rem',
            }}
          >
            M
          </div>
          <div>
            <div
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '0.9375rem',
                fontWeight: 700,
                color: 'var(--paper)',
                letterSpacing: '0.05em',
              }}
            >
              MOIL LIMITED (MANGANESE ORE INDIA)
            </div>
            <div
              style={{
                fontSize: '0.6875rem',
                color: 'var(--paper-dim)',
                fontFamily: 'var(--font-mono)',
              }}
            >
              AI-Powered Exploration & Shortfall Mitigation Platform • SIH26009
            </div>
          </div>
        </div>

        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            padding: '0.25rem 0.625rem',
            backgroundColor: 'var(--surface)',
            border: '1px solid var(--hairline)',
            borderRadius: '3px',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.6875rem',
            color: 'var(--paper-dim)',
          }}
        >
          <ShieldAlert size={12} style={{ color: 'var(--risk-critical)' }} />
          <span>STATUTORY ACCESS ONLY</span>
        </div>
      </div>

      {/* Center Form & Role Switcher */}
      <div
        style={{
          maxWidth: '1100px',
          margin: '2rem auto',
          width: '100%',
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))',
          gap: '2rem',
          alignItems: 'start',
        }}
      >
        {/* Left: Credential Login */}
        <div
          style={{
            backgroundColor: 'var(--surface)',
            border: '1px solid var(--hairline)',
            borderRadius: '6px',
            padding: '2rem',
            boxShadow: '0 8px 32px rgba(0, 0, 0, 0.4)',
          }}
        >
          <div style={{ marginBottom: '1.5rem' }}>
            <h2
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '1.125rem',
                fontWeight: 700,
                color: 'var(--paper)',
                letterSpacing: '0.04em',
                textTransform: 'uppercase',
              }}
            >
              OPERATIONAL SIGN IN
            </h2>
            <p
              style={{
                fontSize: '0.8125rem',
                color: 'var(--paper-dim)',
                marginTop: '0.375rem',
              }}
            >
              Enter authenticated MOIL LDAP or security dispatch credentials.
            </p>
          </div>

          {error && (
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.625rem',
                padding: '0.75rem',
                backgroundColor: 'rgba(168, 60, 50, 0.15)',
                border: '1px solid var(--risk-critical)',
                borderRadius: '4px',
                color: '#F87171',
                fontSize: '0.75rem',
                fontFamily: 'var(--font-mono)',
                marginBottom: '1.25rem',
              }}
            >
              <AlertCircle size={16} style={{ flexShrink: 0 }} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1.125rem' }}>
            <div>
              <label
                style={{
                  display: 'block',
                  fontSize: '0.75rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--paper-dim)',
                  marginBottom: '0.375rem',
                  textTransform: 'uppercase',
                }}
              >
                Operator / User ID
              </label>
              <div style={{ position: 'relative' }}>
                <User
                  size={16}
                  style={{
                    position: 'absolute',
                    left: '0.75rem',
                    top: '50%',
                    transform: 'translateY(-50%)',
                    color: 'var(--paper-muted)',
                  }}
                />
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="e.g. planner_user or geologist_user"
                  style={{
                    width: '100%',
                    padding: '0.625rem 0.75rem 0.625rem 2.25rem',
                    backgroundColor: 'var(--surface-2)',
                    border: '1px solid var(--hairline)',
                    borderRadius: '4px',
                    color: 'var(--paper)',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.875rem',
                    outline: 'none',
                  }}
                />
              </div>
            </div>

            <div>
              <label
                style={{
                  display: 'block',
                  fontSize: '0.75rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--paper-dim)',
                  marginBottom: '0.375rem',
                  textTransform: 'uppercase',
                }}
              >
                Security Key / Password
              </label>
              <div style={{ position: 'relative' }}>
                <Lock
                  size={16}
                  style={{
                    position: 'absolute',
                    left: '0.75rem',
                    top: '50%',
                    transform: 'translateY(-50%)',
                    color: 'var(--paper-muted)',
                  }}
                />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  style={{
                    width: '100%',
                    padding: '0.625rem 0.75rem 0.625rem 2.25rem',
                    backgroundColor: 'var(--surface-2)',
                    border: '1px solid var(--hairline)',
                    borderRadius: '4px',
                    color: 'var(--paper)',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.875rem',
                    outline: 'none',
                  }}
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              style={{
                marginTop: '0.5rem',
                backgroundColor: 'var(--rust)',
                color: 'var(--paper)',
                border: 'none',
                borderRadius: '4px',
                padding: '0.75rem 1rem',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.8125rem',
                fontWeight: 700,
                letterSpacing: '0.05em',
                cursor: isSubmitting ? 'wait' : 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: '0.5rem',
                transition: 'background-color 0.2s',
              }}
            >
              <span>{isSubmitting ? 'VERIFYING SECURITY TOKENS...' : 'AUTHENTICATE SESSION'}</span>
              <ArrowRight size={16} />
            </button>
          </form>

          <div
            style={{
              marginTop: '1.5rem',
              paddingTop: '1.25rem',
              borderTop: '1px solid var(--hairline)',
              fontSize: '0.6875rem',
              color: 'var(--paper-muted)',
              lineHeight: 1.4,
            }}
          >
            🔒 Protected by RBAC policy matrix & DGMS regulation locks. All actions logged to immutable audit ledger.
          </div>
        </div>

        {/* Right: One-Click Demo Role Switcher */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Sparkles size={16} style={{ color: 'var(--rust)' }} />
            <h3
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '0.875rem',
                fontWeight: 700,
                color: 'var(--paper)',
                letterSpacing: '0.04em',
                textTransform: 'uppercase',
                margin: 0,
              }}
            >
              ONE-CLICK RBAC DEMO IDENTITIES
            </h3>
          </div>
          <p style={{ fontSize: '0.75rem', color: 'var(--paper-dim)', margin: 0 }}>
            Select any predefined role below to test gated features and operational permissions:
          </p>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.625rem', marginTop: '0.25rem' }}>
            {DEMO_ACCOUNTS.map((account) => {
              const Icon = ROLE_ICONS[account.role] || Shield;
              const borderColor = ROLE_BORDER_COLORS[account.role];

              return (
                <button
                  key={account.username}
                  onClick={() => handleDemoSelect(account.username)}
                  disabled={isSubmitting}
                  style={{
                    backgroundColor: 'var(--surface)',
                    border: `1px solid var(--hairline)`,
                    borderLeft: `4px solid ${borderColor}`,
                    borderRadius: '4px',
                    padding: '0.875rem 1rem',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    textAlign: 'left',
                    cursor: isSubmitting ? 'wait' : 'pointer',
                    transition: 'all 0.15s ease',
                  }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.backgroundColor = 'var(--surface-2)';
                    e.currentTarget.style.borderColor = borderColor;
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.backgroundColor = 'var(--surface)';
                    e.currentTarget.style.borderColor = 'var(--hairline)';
                    e.currentTarget.style.borderLeftColor = borderColor;
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.875rem' }}>
                    <div
                      style={{
                        width: '32px',
                        height: '32px',
                        borderRadius: '4px',
                        backgroundColor: 'var(--surface-2)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        color: borderColor,
                      }}
                    >
                      <Icon size={18} />
                    </div>
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <span style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--paper)' }}>
                          {account.title}
                        </span>
                        <span
                          style={{
                            fontFamily: 'var(--font-mono)',
                            fontSize: '0.625rem',
                            fontWeight: 700,
                            padding: '0.125rem 0.375rem',
                            backgroundColor: 'var(--surface-3)',
                            borderRadius: '2px',
                            color: borderColor,
                            textTransform: 'uppercase',
                          }}
                        >
                          {account.role.replace('_', ' ')}
                        </span>
                      </div>
                      <div
                        style={{
                          fontSize: '0.6875rem',
                          color: 'var(--paper-dim)',
                          marginTop: '0.25rem',
                          maxWidth: '420px',
                        }}
                      >
                        {account.description}
                      </div>
                    </div>
                  </div>

                  <ArrowRight size={16} style={{ color: 'var(--paper-muted)', flexShrink: 0 }} />
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Bottom Regulatory Footer */}
      <div
        style={{
          textAlign: 'center',
          fontSize: '0.6875rem',
          fontFamily: 'var(--font-mono)',
          color: 'var(--paper-muted)',
          maxWidth: '800px',
          margin: '0 auto',
        }}
      >
        MANGANESE ORE (INDIA) LIMITED • GOVT. OF INDIA ENTERPRISE • BALAGHAT UNDERGROUND & OPENCRAFT MINES
      </div>
    </div>
  );
};
