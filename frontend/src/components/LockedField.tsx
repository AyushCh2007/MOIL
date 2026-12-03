import React from 'react';
import { Lock, ShieldAlert } from 'lucide-react';

interface LockedFieldProps {
  label: string;
  value: string | number;
  unit?: string;
  description?: string;
  parameterName?: string;
}

export const LockedField: React.FC<LockedFieldProps> = ({
  label,
  value,
  unit,
  description,
  parameterName,
}) => {
  return (
    <div
      style={{
        backgroundColor: 'var(--surface-2)',
        border: '1px solid rgba(168, 60, 50, 0.35)',
        borderRadius: '4px',
        padding: '0.875rem 1rem',
        position: 'relative',
        display: 'flex',
        flexDirection: 'column',
        gap: '0.5rem',
        opacity: 0.92,
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Lock size={14} style={{ color: 'var(--risk-critical)' }} />
          <span
            style={{
              fontSize: '0.8125rem',
              fontWeight: 600,
              color: 'var(--paper)',
              fontFamily: 'var(--font-sans)',
            }}
          >
            {label}
          </span>
        </div>

        <span
          title="DGMS Regulation 155 / Mines Act 1952: Modification of certified blast geometry & explosive charges via automated software is strictly prohibited to prevent bench instability, ground vibration, and flyrock risk."
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.25rem',
            padding: '0.125rem 0.375rem',
            backgroundColor: 'rgba(168, 60, 50, 0.15)',
            border: '1px solid var(--risk-critical)',
            borderRadius: '2px',
            color: '#F87171',
            fontSize: '0.625rem',
            fontFamily: 'var(--font-mono)',
            fontWeight: 700,
            letterSpacing: '0.05em',
            cursor: 'help',
          }}
        >
          <ShieldAlert size={10} />
          DGMS LOCKED
        </span>
      </div>

      <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem' }}>
        <input
          type="text"
          value={value}
          disabled
          readOnly
          style={{
            backgroundColor: 'var(--surface)',
            border: '1px solid var(--hairline)',
            borderRadius: '3px',
            padding: '0.375rem 0.625rem',
            color: 'var(--paper-dim)',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.875rem',
            fontWeight: 600,
            width: '100%',
            cursor: 'not-allowed',
          }}
        />
        {unit && (
          <span
            style={{
              fontFamily: 'var(--font-mono)',
              fontSize: '0.75rem',
              color: 'var(--paper-muted)',
              whiteSpace: 'nowrap',
            }}
          >
            {unit}
          </span>
        )}
      </div>

      <div
        style={{
          fontSize: '0.6875rem',
          color: 'var(--paper-muted)',
          lineHeight: 1.3,
        }}
      >
        {description || `Statutory DGMS baseline parameter: ${parameterName || label}`}
      </div>
    </div>
  );
};
