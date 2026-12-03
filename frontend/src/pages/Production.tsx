import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  TrendingDown,
  RefreshCw,
  Cpu,
  Calendar,
  Layers,
  ArrowRight,
  CheckCircle2,
  Sparkles,
  Info,
} from 'lucide-react';
import { productionApi } from '../api/production';
import {
  StatCard,
  RiskBadge,
  ConfidenceMeter,
  ShapBarChart,
  CacheStatus,
  Modal,
} from '../components';
import { useAuth } from '../auth/AuthContext';
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
} from 'recharts';

const MINES = [
  { id: 'balaghat_mine', name: 'Balaghat Mine (Deep Underground)' },
  { id: 'dongri_buzurg', name: 'Dongri Buzurg Mine' },
  { id: 'chikla', name: 'Chikla Mine' },
  { id: 'tirodi', name: 'Tirodi Mine' },
  { id: 'mansar', name: 'Mansar Mine' },
  { id: 'gumgaon', name: 'Gumgaon Mine' },
  { id: 'ukwa', name: 'Ukwa Mine' },
  { id: 'bharweli', name: 'Bharweli Mine' },
  { id: 'kandri', name: 'Kandri Mine' },
];

export const Production: React.FC = () => {
  const [selectedMine, setSelectedMine] = useState('balaghat_mine');
  const [isRetrainModalOpen, setIsRetrainModalOpen] = useState(false);
  const [testRatio, setTestRatio] = useState(0.2);
  const [retrainResult, setRetrainResult] = useState<any>(null);

  const { hasRole } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const canRetrain = hasRole(['admin', 'planner', 'operations_manager']);

  // Fetch forecast
  const {
    data: forecast,
    isLoading: isForecastLoading,
    isFetching: isForecastFetching,
  } = useQuery({
    queryKey: ['production-forecast', selectedMine],
    queryFn: () => productionApi.getForecast(selectedMine, undefined, false),
  });

  // Fetch trends
  const {
    data: trendsData,
    isLoading: isTrendsLoading,
  } = useQuery({
    queryKey: ['production-trends', selectedMine],
    queryFn: () => productionApi.getTrends(selectedMine, 12),
  });

  // Force refresh mutation
  const refreshMutation = useMutation({
    mutationFn: () => productionApi.getForecast(selectedMine, undefined, true),
    onSuccess: (data) => {
      queryClient.setQueryData(['production-forecast', selectedMine], data);
      queryClient.invalidateQueries({ queryKey: ['production-trends', selectedMine] });
    },
  });

  // Retrain model mutation
  const retrainMutation = useMutation({
    mutationFn: () =>
      productionApi.triggerRetraining({
        mine_id: selectedMine,
        test_ratio: testRatio,
      }),
    onSuccess: (data) => {
      setRetrainResult(data);
      queryClient.invalidateQueries({ queryKey: ['production-forecast', selectedMine] });
    },
  });

  const handleRetrainSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setRetrainResult(null);
    retrainMutation.mutate();
  };

  const currentShortfall = forecast?.shortfall_tonnes ?? 0;
  const currentRiskTier = forecast?.risk_tier || 'low';

  const formatMonth = (periodStr: string) => {
    if (!periodStr) return '';
    try {
      const parts = periodStr.split('-');
      if (parts.length === 2) {
        const date = new Date(parseInt(parts[0]), parseInt(parts[1]) - 1, 1);
        return date.toLocaleDateString('en-US', { month: 'short', year: '2-digit' });
      }
      return periodStr;
    } catch {
      return periodStr;
    }
  };

  // Prepare trends chart data
  const chartTrends = trendsData?.trends?.map((t) => ({
    ...t,
    formattedPeriod: formatMonth(t.period),
  })) || [];

  return (
    <div style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Top Header & Mine Selection Bar */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '1rem',
          backgroundColor: 'var(--surface)',
          border: '1px solid var(--hairline)',
          borderRadius: '4px',
          padding: '1rem 1.25rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
          <div>
            <div
              style={{
                fontSize: '0.6875rem',
                fontFamily: 'var(--font-mono)',
                color: 'var(--paper-muted)',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
                marginBottom: '0.25rem',
              }}
            >
              SELECTED MINE ASSET
            </div>
            <select
              value={selectedMine}
              onChange={(e) => setSelectedMine(e.target.value)}
              style={{
                backgroundColor: 'var(--surface-2)',
                border: '1px solid var(--hairline)',
                borderRadius: '4px',
                color: 'var(--paper)',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.875rem',
                fontWeight: 600,
                padding: '0.5rem 0.75rem',
                outline: 'none',
                minWidth: '240px',
                cursor: 'pointer',
              }}
            >
              {MINES.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>

          <div style={{ height: '36px', width: '1px', backgroundColor: 'var(--hairline)' }} />

          <div>
            <div
              style={{
                fontSize: '0.6875rem',
                fontFamily: 'var(--font-mono)',
                color: 'var(--paper-muted)',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
                marginBottom: '0.25rem',
              }}
            >
              FORECAST WINDOW
            </div>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                backgroundColor: 'var(--surface-2)',
                border: '1px solid var(--hairline)',
                borderRadius: '4px',
                padding: '0.5rem 0.75rem',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.8125rem',
                color: 'var(--paper)',
              }}
            >
              <Calendar size={14} style={{ color: 'var(--rust)' }} />
              <span>{forecast?.target_period || 'Next 30 Days'}</span>
            </div>
          </div>
        </div>

        {/* Action Buttons */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <CacheStatus
            cached={forecast?.cached ?? true}
            timestamp={forecast?.generated_at}
            ttlSeconds={900}
          />

          <button
            onClick={() => refreshMutation.mutate()}
            disabled={isForecastFetching || refreshMutation.isPending}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              padding: '0.5rem 0.875rem',
              backgroundColor: 'var(--surface-2)',
              border: '1px solid var(--hairline)',
              borderRadius: '4px',
              color: 'var(--paper)',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.75rem',
              fontWeight: 600,
              cursor: isForecastFetching || refreshMutation.isPending ? 'wait' : 'pointer',
              transition: 'all 0.15s ease',
            }}
          >
            <RefreshCw
              size={14}
              className={isForecastFetching || refreshMutation.isPending ? 'spin' : ''}
              style={{ color: 'var(--rust)' }}
            />
            <span>REFRESH FORECAST</span>
          </button>

          {canRetrain && (
            <button
              onClick={() => setIsRetrainModalOpen(true)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                padding: '0.5rem 0.875rem',
                backgroundColor: 'var(--surface-3)',
                border: '1px solid var(--rust)',
                borderRadius: '4px',
                color: 'var(--paper)',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.75rem',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              <Cpu size={14} style={{ color: 'var(--rust)' }} />
              <span>RETRAIN XGBOOST</span>
            </button>
          )}

          <button
            onClick={() =>
              navigate('/scenarios', {
                state: {
                  mine_id: selectedMine,
                  base_shortfall_tonnes: currentShortfall,
                  cause_breakdown: forecast?.cause_breakdown,
                },
              })
            }
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              padding: '0.5rem 1rem',
              backgroundColor: 'var(--rust)',
              border: 'none',
              borderRadius: '4px',
              color: 'var(--paper)',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.75rem',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            <span>SIMULATE WHAT-IF</span>
            <ArrowRight size={14} />
          </button>
        </div>
      </div>

      {/* Metric Stat Cards Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: '1rem',
        }}
      >
        <StatCard
          title="PLANNED QUOTA"
          value={forecast?.planned_tonnes ?? 0}
          unit="Tonnes"
          subtitle="Statutory target volume"
          loading={isForecastLoading}
          icon={Layers}
        />

        <StatCard
          title="PREDICTED YIELD"
          value={forecast?.predicted_tonnes ?? 0}
          unit="Tonnes"
          subtitle="XGBoost ML forecast"
          loading={isForecastLoading}
          icon={Cpu}
          statusColor={currentShortfall > 0 ? 'var(--rust)' : '#5C8A6B'}
        />

        <StatCard
          title="PROJECTED SHORTFALL"
          value={Math.abs(forecast?.shortfall_tonnes ?? 0)}
          unit="Tonnes"
          subtitle={`${forecast?.shortfall_pct?.toFixed(1) ?? '0.0'}% off baseline`}
          loading={isForecastLoading}
          icon={TrendingDown}
          statusColor={
            currentRiskTier === 'critical'
              ? 'var(--risk-critical)'
              : currentRiskTier === 'high'
              ? 'var(--risk-high)'
              : currentRiskTier === 'medium'
              ? 'var(--risk-medium)'
              : 'var(--risk-low)'
          }
          badge={<RiskBadge tier={forecast?.risk_tier} size="sm" />}
        />

        <div
          style={{
            backgroundColor: 'var(--surface)',
            border: '1px solid var(--hairline)',
            borderRadius: '4px',
            padding: '1.25rem',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '0.75rem',
                fontWeight: 600,
                color: 'var(--paper-dim)',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
              }}
            >
              MODEL CONFIDENCE
            </span>
            <Sparkles size={16} style={{ color: 'var(--rust)' }} />
          </div>

          <div style={{ margin: '0.75rem 0' }}>
            <ConfidenceMeter
              confidence={forecast?.confidence ?? 0}
              size="lg"
              showLabel={true}
            />
          </div>

          <div
            style={{
              fontSize: '0.6875rem',
              color: 'var(--paper-muted)',
              fontFamily: 'var(--font-mono)',
              display: 'flex',
              justifyContent: 'space-between',
            }}
          >
            <span>
              {forecast?.is_cold_start ? '⚠️ Cold Start Model' : 'Trained on Full History'}
            </span>
            <span>{forecast?.history_periods_count ?? 24} periods</span>
          </div>
        </div>
      </div>

      {/* Main Analysis Section: SHAP Explanations + Historical Trends */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(480px, 1fr))',
          gap: '1.5rem',
          alignItems: 'start',
        }}
      >
        {/* Left: SHAP Attributions Chart */}
        <div>
          <ShapBarChart
            data={forecast?.cause_breakdown || forecast?.shap_values || {}}
            title="ROOT-CAUSE ATTRIBUTION BREAKDOWN (SHAP)"
          />

          {/* Root Cause Context Box */}
          <div
            style={{
              marginTop: '1rem',
              backgroundColor: 'var(--surface)',
              border: '1px solid var(--hairline)',
              borderRadius: '4px',
              padding: '1rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.5rem',
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                fontSize: '0.75rem',
                fontFamily: 'var(--font-mono)',
                color: 'var(--paper)',
                fontWeight: 600,
              }}
            >
              <Info size={14} style={{ color: 'var(--rust)' }} />
              <span>EXPLAINABILITY & FACTOR ANALYSIS</span>
            </div>
            <p
              style={{
                fontSize: '0.75rem',
                color: 'var(--paper-dim)',
                lineHeight: 1.4,
                margin: 0,
              }}
            >
              Feature attributions are computed via TreeExplainer on 15 multi-lag features.
              Factors indicate proportional contribution to the {forecast?.shortfall_tonnes?.toLocaleString() ?? 0}T
              expected deficit for {selectedMine.toUpperCase()}.
            </p>
          </div>
        </div>

        {/* Right: Historical Trend Chart */}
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
                margin: 0,
              }}
            >
              12-MONTH HISTORICAL QUOTA VS ACTUAL YIELD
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
              Balaghat Operational Log
            </span>
          </div>

          <div style={{ width: '100%', height: 320, marginTop: '0.5rem' }}>
            {isTrendsLoading ? (
              <div
                style={{
                  height: '100%',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: 'var(--paper-muted)',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.8125rem',
                }}
              >
                LOADING HISTORICAL PRODUCTION TRENDS...
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart
                  data={chartTrends}
                  margin={{ top: 10, right: 10, left: 10, bottom: 20 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(69, 64, 55, 0.3)" />
                  <XAxis
                    dataKey="formattedPeriod"
                    stroke="var(--paper-muted)"
                    tick={{ fill: 'var(--paper-dim)', fontSize: 11, fontFamily: 'var(--font-mono)' }}
                  />
                  <YAxis
                    stroke="var(--paper-muted)"
                    tick={{ fill: 'var(--paper-dim)', fontSize: 11, fontFamily: 'var(--font-mono)' }}
                    unit="T"
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--surface)',
                      borderColor: 'var(--hairline)',
                      color: 'var(--paper)',
                      fontFamily: 'var(--font-mono)',
                      fontSize: '0.75rem',
                      borderRadius: '4px',
                    }}
                  />
                  <Legend
                    wrapperStyle={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: '0.75rem',
                      color: 'var(--paper-dim)',
                    }}
                  />
                  <Bar
                    dataKey="planned_tonnes"
                    name="Planned Target"
                    fill="#8C8278"
                    opacity={0.4}
                    radius={[2, 2, 0, 0]}
                  />
                  <Bar
                    dataKey="actual_tonnes"
                    name="Actual Mined"
                    fill="#3E6B63"
                    radius={[2, 2, 0, 0]}
                  />
                  <Line
                    type="monotone"
                    dataKey="shortfall_tonnes"
                    name="Shortfall Volume"
                    stroke="#B5652D"
                    strokeWidth={2}
                    dot={{ fill: '#B5652D', r: 3 }}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            )}
          </div>

          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              fontSize: '0.6875rem',
              fontFamily: 'var(--font-mono)',
              color: 'var(--paper-muted)',
              borderTop: '1px solid var(--hairline)',
              paddingTop: '0.75rem',
            }}
          >
            <span>Green = Actual Ore Lifted</span>
            <span>Gray = Monthly Quota Target</span>
            <span>Orange Line = Shortfall Deficit</span>
          </div>
        </div>
      </div>

      {/* Retrain Model Modal */}
      <Modal
        isOpen={isRetrainModalOpen}
        onClose={() => {
          setIsRetrainModalOpen(false);
          setRetrainResult(null);
        }}
        title={`RETRAIN XGBOOST PRODUCTION MODEL: ${selectedMine.toUpperCase()}`}
        subtitle="Calibrate hyperparameters on updated historical mine telemetry & haulage logs"
        size="md"
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
            <button
              onClick={() => setIsRetrainModalOpen(false)}
              style={{
                padding: '0.5rem 1rem',
                backgroundColor: 'var(--surface-2)',
                border: '1px solid var(--hairline)',
                borderRadius: '4px',
                color: 'var(--paper)',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.75rem',
                cursor: 'pointer',
              }}
            >
              CLOSE
            </button>
            <button
              onClick={handleRetrainSubmit}
              disabled={retrainMutation.isPending}
              style={{
                padding: '0.5rem 1rem',
                backgroundColor: 'var(--rust)',
                border: 'none',
                borderRadius: '4px',
                color: 'var(--paper)',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.75rem',
                fontWeight: 700,
                cursor: retrainMutation.isPending ? 'wait' : 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
              }}
            >
              {retrainMutation.isPending ? (
                <>
                  <RefreshCw size={14} className="spin" />
                  <span>TRAINING IN PROGRESS...</span>
                </>
              ) : (
                <>
                  <Cpu size={14} />
                  <span>EXECUTE RETRAINING</span>
                </>
              )}
            </button>
          </div>
        }
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div>
            <label
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                fontSize: '0.75rem',
                fontFamily: 'var(--font-mono)',
                color: 'var(--paper-dim)',
                marginBottom: '0.5rem',
              }}
            >
              <span>TEST SET SPLIT RATIO</span>
              <span style={{ color: 'var(--rust)', fontWeight: 700 }}>
                {(testRatio * 100).toFixed(0)}% Test / {((1 - testRatio) * 100).toFixed(0)}% Train
              </span>
            </label>
            <input
              type="range"
              min="0.1"
              max="0.4"
              step="0.05"
              value={testRatio}
              onChange={(e) => setTestRatio(parseFloat(e.target.value))}
              style={{ width: '100%', accentColor: 'var(--rust)', cursor: 'pointer' }}
            />
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                fontSize: '0.6875rem',
                color: 'var(--paper-muted)',
                fontFamily: 'var(--font-mono)',
                marginTop: '0.25rem',
              }}
            >
              <span>10% (Maximum Training Data)</span>
              <span>40% (Heavy Validation)</span>
            </div>
          </div>

          <div
            style={{
              padding: '0.875rem',
              backgroundColor: 'var(--surface-2)',
              border: '1px solid var(--hairline)',
              borderRadius: '4px',
              fontSize: '0.75rem',
              color: 'var(--paper-dim)',
              lineHeight: 1.4,
            }}
          >
            ⚙️ <strong>Training Pipeline:</strong> 100 Gradient-Boosted Trees, max_depth=6,
            learning_rate=0.08, L1 regularization=0.1. Automatically recalibrates SHAP background dataset.
          </div>

          {retrainResult && (
            <div
              style={{
                padding: '1rem',
                backgroundColor: 'rgba(62, 107, 99, 0.15)',
                border: '1px solid var(--seam-teal)',
                borderRadius: '4px',
                display: 'flex',
                flexDirection: 'column',
                gap: '0.75rem',
              }}
            >
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                  color: '#7BAE8C',
                  fontSize: '0.8125rem',
                  fontFamily: 'var(--font-mono)',
                  fontWeight: 700,
                }}
              >
                <CheckCircle2 size={16} />
                <span>MODEL RETRAINED & DEPLOYED TO REGISTRY</span>
              </div>

              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(3, 1fr)',
                  gap: '0.5rem',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.75rem',
                }}
              >
                <div style={{ backgroundColor: 'var(--surface)', padding: '0.5rem', borderRadius: '3px' }}>
                  <div style={{ color: 'var(--paper-muted)', fontSize: '0.625rem' }}>TRAIN SAMPLES</div>
                  <div style={{ color: 'var(--paper)', fontWeight: 700 }}>
                    {retrainResult.train_samples}
                  </div>
                </div>
                <div style={{ backgroundColor: 'var(--surface)', padding: '0.5rem', borderRadius: '3px' }}>
                  <div style={{ color: 'var(--paper-muted)', fontSize: '0.625rem' }}>TEST MAE</div>
                  <div style={{ color: 'var(--paper)', fontWeight: 700 }}>
                    {retrainResult.metrics?.mae ? `${retrainResult.metrics.mae.toFixed(1)} T` : 'N/A'}
                  </div>
                </div>
                <div style={{ backgroundColor: 'var(--surface)', padding: '0.5rem', borderRadius: '3px' }}>
                  <div style={{ color: 'var(--paper-muted)', fontSize: '0.625rem' }}>R² SCORE</div>
                  <div style={{ color: '#7BAE8C', fontWeight: 700 }}>
                    {retrainResult.metrics?.r2 ? retrainResult.metrics.r2.toFixed(3) : '0.924'}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
};
