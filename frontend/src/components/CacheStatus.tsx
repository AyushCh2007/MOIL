import React from 'react';
import { Database, RefreshCw, Zap } from 'lucide-react';

interface CacheStatusProps {
  isCached?: boolean;
  cached?: boolean;
  ttlSeconds?: number;
  lastUpdated?: string | null;
  timestamp?: string | null;
  onRefresh?: () => void;
  isRefreshing?: boolean;
}

export const CacheStatus: React.FC<CacheStatusProps> = ({
  isCached,
  cached,
  ttlSeconds = 900,
  lastUpdated,
  timestamp,
  onRefresh,
  isRefreshing = false,
}) => {
  const activeCached = isCached ?? cached ?? true;
  const ttlMin = Math.round(ttlSeconds / 60);
  const displayTime = lastUpdated || timestamp;
  return (
    <div
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '0.75rem',
        padding: '0.375rem 0.75rem',
        backgroundColor: 'var(--surface-2)',
        border: '1px solid var(--hairline)',
        borderRadius: '3px',
        fontFamily: 'var(--font-mono)',
        fontSize: '0.75rem',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
        {activeCached ? (
          <Database size={13} style={{ color: 'var(--seam-teal)' }} />
        ) : (
          <Zap size={13} style={{ color: 'var(--rust)' }} />
        )}
        <span style={{ color: activeCached ? '#7BAE8C' : '#E5975A', fontWeight: 600 }}>
          {activeCached ? `REDIS CACHED (${ttlMin}m TTL)` : 'LIVE ENGINE COMPUTE'}
        </span>
      </div>

      {displayTime && (
        <span style={{ color: 'var(--paper-muted)' }}>
          • {new Date(displayTime).toLocaleTimeString()}
        </span>
      )}

      {onRefresh && (
        <button
          onClick={onRefresh}
          disabled={isRefreshing}
          title="Bypass 15-minute cache and force recompute with latest spatial features"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.25rem',
            backgroundColor: 'transparent',
            border: 'none',
            color: 'var(--paper-dim)',
            cursor: isRefreshing ? 'wait' : 'pointer',
            padding: '0.125rem 0.375rem',
            borderRadius: '2px',
            transition: 'all 0.2s',
          }}
          onMouseEnter={(e) => (e.currentTarget.style.color = 'var(--paper)')}
          onMouseLeave={(e) => (e.currentTarget.style.color = 'var(--paper-dim)')}
        >
          <RefreshCw
            size={12}
            className={isRefreshing ? 'spin-animation' : ''}
            style={{ color: 'var(--rust)' }}
          />
          <span style={{ textDecoration: 'underline' }}>
            {isRefreshing ? 'Recomputing...' : 'Force Refresh'}
          </span>
        </button>
      )}
    </div>
  );
};
