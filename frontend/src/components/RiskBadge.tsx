import React from 'react';
import { ShieldCheck, AlertTriangle, AlertOctagon, Flame } from 'lucide-react';

export type RiskTierType = 'low' | 'medium' | 'high' | 'critical' | string;

interface RiskBadgeProps {
  tier?: RiskTierType | null;
  size?: 'sm' | 'md' | 'lg';
  showIcon?: boolean;
}

export const RiskBadge: React.FC<RiskBadgeProps> = ({
  tier = 'low',
  size = 'md',
  showIcon = true,
}) => {
  const normalizedTier = (tier || 'low').toLowerCase();

  const getTierConfig = (t: string) => {
    switch (t) {
      case 'low':
        return {
          label: 'LOW RISK',
          bg: 'rgba(92, 138, 107, 0.18)',
          border: '#5C8A6B',
          text: '#7BAE8C',
          icon: ShieldCheck,
        };
      case 'medium':
        return {
          label: 'MEDIUM RISK',
          bg: 'rgba(217, 164, 65, 0.18)',
          border: '#D9A441',
          text: '#F2C15E',
          icon: AlertTriangle,
        };
      case 'high':
        return {
          label: 'HIGH RISK',
          bg: 'rgba(201, 122, 61, 0.18)',
          border: '#C97A3D',
          text: '#E5975A',
          icon: AlertOctagon,
        };
      case 'critical':
        return {
          label: 'CRITICAL RISK',
          bg: 'rgba(168, 60, 50, 0.22)',
          border: '#A83C32',
          text: '#F87171',
          icon: Flame,
        };
      default:
        return {
          label: t.toUpperCase(),
          bg: 'rgba(140, 130, 120, 0.18)',
          border: 'var(--hairline)',
          text: 'var(--paper-dim)',
          icon: AlertTriangle,
        };
    }
  };

  const config = getTierConfig(normalizedTier);
  const IconComponent = config.icon;

  const sizeStyles = {
    sm: { padding: '0.125rem 0.375rem', fontSize: '0.6875rem', iconSize: 12, gap: '0.25rem' },
    md: { padding: '0.25rem 0.625rem', fontSize: '0.75rem', iconSize: 14, gap: '0.375rem' },
    lg: { padding: '0.375rem 0.875rem', fontSize: '0.875rem', iconSize: 16, gap: '0.5rem' },
  }[size];

  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: sizeStyles.gap,
        padding: sizeStyles.padding,
        fontSize: sizeStyles.fontSize,
        fontFamily: 'var(--font-mono)',
        fontWeight: 600,
        textTransform: 'uppercase',
        letterSpacing: '0.05em',
        backgroundColor: config.bg,
        border: `1px solid ${config.border}`,
        borderRadius: '3px',
        color: config.text,
        lineHeight: 1,
        whiteSpace: 'nowrap',
      }}
    >
      {showIcon && <IconComponent size={sizeStyles.iconSize} />}
      <span>{config.label}</span>
    </span>
  );
};
