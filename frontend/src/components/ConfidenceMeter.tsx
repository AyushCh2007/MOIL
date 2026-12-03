import React from 'react';

interface ConfidenceMeterProps {
  value?: number; // 0.0 - 1.0 or 0 - 100
  score?: number;
  confidence?: number;
  label?: string;
  showLabel?: boolean;
  showPercent?: boolean;
  size?: 'sm' | 'md' | 'lg' | string;
}

export const ConfidenceMeter: React.FC<ConfidenceMeterProps> = ({
  value,
  score,
  confidence,
  label = 'CONFIDENCE',
  showLabel = true,
  showPercent = true,
  size = 'md',
}) => {
  const actualValue = value ?? score ?? confidence ?? 0;
  // Normalize value to 0-100
  const normalized = actualValue <= 1.0 ? Math.round(actualValue * 100) : Math.min(100, Math.max(0, Math.round(actualValue)));

  const getColor = (pct: number) => {
    if (pct >= 80) return '#5C8A6B'; // Low risk / high confidence
    if (pct >= 55) return '#D9A441'; // Medium
    if (pct >= 35) return '#C97A3D'; // High risk
    return '#A83C32'; // Low confidence
  };

  const color = getColor(normalized);

  const heights = {
    sm: { bar: '4px', text: '0.6875rem' },
    md: { bar: '6px', text: '0.75rem' },
    lg: { bar: '8px', text: '0.875rem' },
  }[size as 'sm' | 'md' | 'lg'] || { bar: '6px', text: '0.75rem' };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem', width: '100%' }}>
      {(showLabel || showPercent) && (
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            fontFamily: 'var(--font-mono)',
            fontSize: heights.text,
            color: 'var(--paper-dim)',
          }}
        >
          {showLabel ? <span>{label}</span> : <span />}
          {showPercent && (
            <span style={{ fontWeight: 600, color }}>
              {normalized}%
            </span>
          )}
        </div>
      )}
      <div
        style={{
          width: '100%',
          height: heights.bar,
          backgroundColor: 'var(--surface-3)',
          borderRadius: '2px',
          overflow: 'hidden',
          border: '1px solid var(--hairline)',
        }}
      >
        <div
          style={{
            width: `${normalized}%`,
            height: '100%',
            backgroundColor: color,
            transition: 'width 0.4s ease-out',
          }}
        />
      </div>
    </div>
  );
};
