import React from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Cell,
  CartesianGrid,
} from 'recharts';

interface ShapBarChartProps {
  data: Record<string, number>;
  title?: string;
  isPercentage?: boolean;
}

const FEATURE_NAME_MAP: Record<string, string> = {
  equipment_breakdown: 'Equipment Breakdown & Failures',
  equipment_availability_pct: 'Equipment Availability %',
  equipment_downtime_hours: 'Equipment Downtime (hrs)',
  blasting_delay_hours: 'Blasting Schedule Delays',
  blasting_delays: 'Blasting Delays',
  shortfall_lag_1: 'Previous Month Shortfall (Lag 1)',
  shortfall_lag_2: 'Shortfall Lag 2',
  shortfall_lag_3: 'Shortfall Lag 3',
  shortfall_roll_mean_3: '3-Month Rolling Shortfall Avg',
  shortfall_roll_std_3: 'Shortfall Volatility (Std)',
  monsoon_flag: 'Monsoon Seasonal Factor',
  monsoon_impact: 'Monsoon Heavy Inflow',
  planned_tonnes: 'Target Quota Volume',
  actual_tonnes_lag_1: 'Previous Month Output',
  grade_variance: 'Ore Grade Fluctuations',
  logistics_haulage_choke: 'Haulage & Transport Choke',
  haulage_bottlenecks: 'Haulage Bottlenecks',
};

export const ShapBarChart: React.FC<ShapBarChartProps> = ({
  data,
  title = 'SHAP ROOT-CAUSE FEATURE ATTRIBUTIONS (EXPLAINABLE AI)',
  isPercentage = true,
}) => {
  if (!data || Object.keys(data).length === 0) {
    return (
      <div
        style={{
          padding: '2rem',
          textAlign: 'center',
          backgroundColor: 'var(--surface-2)',
          border: '1px solid var(--hairline)',
          borderRadius: '4px',
          color: 'var(--paper-dim)',
          fontFamily: 'var(--font-mono)',
          fontSize: '0.8125rem',
        }}
      >
        NO SHAP EXPLAINABILITY DATA AVAILABLE FOR CURRENT FORECAST
      </div>
    );
  }

  const chartData = Object.entries(data)
    .map(([key, value]) => ({
      rawKey: key,
      displayName: FEATURE_NAME_MAP[key] || key.replace(/_/g, ' ').toUpperCase(),
      value: Number(value),
    }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 8); // Top 8 contributors

  const getBarColor = (index: number) => {
    // Gradient of rust, orange, amber, teal
    const colors = [
      '#B5652D', // Primary Rust
      '#C97A3D', // High risk orange
      '#D9A441', // Amber
      '#7A8B7B', // Muted sage
      '#3E6B63', // Seam teal
      '#5C8A6B', // Low risk green
      '#8C8278', // Paper dim
      '#665C54', // Surface border
    ];
    return colors[index % colors.length];
  };

  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      const item = payload[0].payload;
      return (
        <div
          style={{
            backgroundColor: 'var(--surface)',
            border: '1px solid var(--rust)',
            padding: '0.625rem 0.875rem',
            borderRadius: '4px',
            boxShadow: '0 4px 16px rgba(0,0,0,0.5)',
            fontFamily: 'var(--font-mono)',
          }}
        >
          <div style={{ color: 'var(--paper)', fontSize: '0.8125rem', fontWeight: 600, marginBottom: '0.25rem' }}>
            {item.displayName}
          </div>
          <div style={{ color: 'var(--rust)', fontSize: '0.875rem', fontWeight: 700 }}>
            {item.value.toFixed(1)}{isPercentage ? '%' : ''} Attribution Impact
          </div>
          <div style={{ color: 'var(--paper-muted)', fontSize: '0.6875rem', marginTop: '0.25rem' }}>
            Feature ID: {item.rawKey}
          </div>
        </div>
      );
    }
    return null;
  };

  return (
    <div
      style={{
        backgroundColor: 'var(--surface)',
        border: '1px solid var(--hairline)',
        borderRadius: '4px',
        padding: '1.25rem',
        display: 'flex',
        flexDirection: 'column',
        gap: '0.75rem',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h4
          style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.8125rem',
            fontWeight: 600,
            color: 'var(--paper)',
            letterSpacing: '0.05em',
            textTransform: 'uppercase',
          }}
        >
          {title}
        </h4>
        <span
          style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.6875rem',
            color: 'var(--paper-muted)',
            backgroundColor: 'var(--surface-2)',
            padding: '0.125rem 0.375rem',
            borderRadius: '2px',
            border: '1px solid var(--hairline)',
          }}
        >
          XGBoost + SHAP TreeExplainer
        </span>
      </div>

      <div style={{ width: '100%', height: 260 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={chartData}
            layout="vertical"
            margin={{ top: 5, right: 30, left: 140, bottom: 5 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(69, 64, 55, 0.3)" horizontal={false} />
            <XAxis
              type="number"
              stroke="var(--paper-muted)"
              tick={{ fill: 'var(--paper-dim)', fontSize: 11, fontFamily: 'var(--font-mono)' }}
              unit={isPercentage ? '%' : ''}
            />
            <YAxis
              type="category"
              dataKey="displayName"
              stroke="var(--paper-muted)"
              tick={{ fill: 'var(--paper)', fontSize: 11, fontFamily: 'var(--font-sans)' }}
              width={135}
            />
            <Tooltip content={<CustomTooltip />} />
            <Bar dataKey="value" radius={[0, 3, 3, 0]} maxBarSize={20}>
              {chartData.map((_, index) => (
                <Cell key={`cell-${index}`} fill={getBarColor(index)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};
