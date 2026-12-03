import React from 'react';
import { CheckCircle2, AlertCircle, HelpCircle } from 'lucide-react';
import { EvidenceFlag } from '../types/exploration';

interface EvidenceBadgeProps {
  flag: EvidenceFlag | string;
  size?: 'sm' | 'md';
}

export const EvidenceBadge: React.FC<EvidenceBadgeProps> = ({
  flag = 'OK',
  size = 'md',
}) => {
  const getFlagConfig = (f: string) => {
    switch (f) {
      case 'OK':
        return {
          label: 'EVIDENCE: HIGH / OK',
          tooltip: 'Multi-modal data verified: Borehole assays & remote sensing confirm prospectivity ground truth.',
          bg: 'rgba(92, 138, 107, 0.15)',
          border: '#5C8A6B',
          text: '#7BAE8C',
          icon: CheckCircle2,
        };
      case 'LOW_EVIDENCE':
        return {
          label: 'LOW EVIDENCE',
          tooltip: 'Limited borehole assay density or indirect remote sensing proxies. Treat score with caution.',
          bg: 'rgba(217, 164, 65, 0.15)',
          border: '#D9A441',
          text: '#F2C15E',
          icon: AlertCircle,
        };
      case 'NO_GROUND_TRUTH':
        return {
          label: 'NO GROUND TRUTH',
          tooltip: 'Zero borehole drill assays in cell. Prediction relies purely on structural & satellite priors.',
          bg: 'rgba(181, 101, 45, 0.2)',
          border: '#B5652D',
          text: '#E5975A',
          icon: HelpCircle,
        };
      default:
        return {
          label: f,
          tooltip: f,
          bg: 'rgba(140, 130, 120, 0.15)',
          border: 'var(--hairline)',
          text: 'var(--paper-dim)',
          icon: HelpCircle,
        };
    }
  };

  const config = getFlagConfig(flag);
  const IconComponent = config.icon;

  const sizeStyles = {
    sm: { padding: '0.125rem 0.375rem', fontSize: '0.6875rem', iconSize: 12 },
    md: { padding: '0.25rem 0.5rem', fontSize: '0.75rem', iconSize: 14 },
  }[size];

  return (
    <span
      title={config.tooltip}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '0.375rem',
        padding: sizeStyles.padding,
        fontSize: sizeStyles.fontSize,
        fontFamily: 'var(--font-mono)',
        fontWeight: 600,
        backgroundColor: config.bg,
        border: `1px solid ${config.border}`,
        borderRadius: '3px',
        color: config.text,
        lineHeight: 1,
        whiteSpace: 'nowrap',
        cursor: 'help',
      }}
    >
      <IconComponent size={sizeStyles.iconSize} />
      <span>{config.label}</span>
    </span>
  );
};
