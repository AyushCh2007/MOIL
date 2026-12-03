import React from 'react';
import { LucideIcon } from 'lucide-react';

interface StatCardProps {
  title?: string;
  label?: string;
  value: string | number;
  unit?: string;
  subtitle?: string;
  subtext?: string;
  change?: string;
  changeType?: 'positive' | 'negative' | 'neutral';
  icon?: LucideIcon;
  status?: string;
  statusColor?: string;
  badge?: React.ReactNode;
  loading?: boolean;
}

export const StatCard: React.FC<StatCardProps> = ({
  title,
  label,
  value,
  unit,
  subtitle,
  subtext,
  change,
  changeType = 'neutral',
  icon: Icon,
  status,
  statusColor,
  badge,
  loading = false,
}) => {
  const displayTitle = title || label || '';
  const displaySubtitle = subtitle || subtext;
  const activeColor = statusColor || (status === 'critical' ? '#A83C32' : status === 'high' ? '#C97A3D' : status === 'medium' ? '#D9A441' : status === 'low' ? '#5C8A6B' : undefined);
  const getChangeColor = () => {
    if (changeType === 'positive') return '#5C8A6B';
    if (changeType === 'negative') return '#A83C32';
    return 'var(--paper-dim)';
  };

  return (
    <div
      style={{
        backgroundColor: 'var(--surface)',
        border: `1px solid ${activeColor ? activeColor : 'var(--hairline)'}`,
        borderRadius: '4px',
        padding: '1.25rem',
        display: 'flex',
        flexDirection: 'column',
        gap: '0.625rem',
        position: 'relative',
        boxShadow: activeColor ? `0 0 12px ${activeColor}18` : 'none',
        transition: 'border-color 0.2s ease, box-shadow 0.2s ease',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span
          style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.75rem',
            fontWeight: 600,
            color: 'var(--paper-dim)',
            letterSpacing: '0.05em',
            textTransform: 'uppercase',
          }}
        >
          {displayTitle}
        </span>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          {badge}
          {Icon && (
            <Icon
              size={18}
              style={{
                color: activeColor || 'var(--paper-muted)',
                opacity: 0.85,
              }}
            />
          )}
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.375rem', marginTop: '0.25rem' }}>
        {loading ? (
          <span
            style={{
              fontFamily: 'var(--font-mono)',
              fontSize: '1.5rem',
              color: 'var(--paper-muted)',
            }}
          >
            --
          </span>
        ) : (
          <>
            <span
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '1.875rem',
                fontWeight: 700,
                color: 'var(--paper)',
                lineHeight: 1.1,
              }}
            >
              {typeof value === 'number' ? value.toLocaleString() : value}
            </span>
            {unit && (
              <span
                style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.875rem',
                  fontWeight: 500,
                  color: 'var(--paper-dim)',
                }}
              >
                {unit}
              </span>
            )}
          </>
        )}
      </div>

      {(displaySubtitle || change) && (
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            fontSize: '0.75rem',
            color: 'var(--paper-muted)',
            marginTop: '0.25rem',
          }}
        >
          {displaySubtitle && <span>{displaySubtitle}</span>}
          {change && (
            <span
              style={{
                fontFamily: 'var(--font-mono)',
                fontWeight: 600,
                color: getChangeColor(),
                marginLeft: 'auto',
              }}
            >
              {change}
            </span>
          )}
        </div>
      )}
    </div>
  );
};
