import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  Database,
  Server,
  Cpu,
  UploadCloud,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Zap,
  HardDrive,
} from 'lucide-react';
import { dataHealthApi } from '../api/dataHealth';
import { ingestionApi } from '../api/ingestion';
import { StatCard } from '../components';
import { useAuth } from '../auth/AuthContext';

const MINES = [
  { id: 'balaghat', name: 'Balaghat Mine' },
  { id: 'dongri_buzurg', name: 'Dongri Buzurg Mine' },
  { id: 'chikla', name: 'Chikla Mine' },
  { id: 'tirodi', name: 'Tirodi Mine' },
  { id: 'mansar', name: 'Mansar Mine' },
  { id: 'gumgaon', name: 'Gumgaon Mine' },
  { id: 'ukwa', name: 'Ukwa Mine' },
  { id: 'bharweli', name: 'Bharweli Mine' },
  { id: 'kandri', name: 'Kandri Mine' },
];

const INGEST_TEMPLATES: Record<string, string> = {
  satellite: JSON.stringify(
    [
      {
        cell_id: 'BAL-C-042',
        date: '2026-09-01',
        source: 'Sentinel-2A / Landsat-9',
        ndvi: 0.48,
        ndvi_anomaly: 0.12,
        land_surface_temp: 32.4,
        soil_moisture: 0.28,
        rainfall_mm: 145.2,
        cloud_fraction: 0.05,
      },
    ],
    null,
    2
  ),
  geology: JSON.stringify(
    [
      {
        cell_id: 'BAL-C-042',
        lithology: 'Manganiferous Quartzite / Gondite',
        distance_to_fault_m: 320.5,
        distance_to_known_occurrence_m: 140.0,
      },
    ],
    null,
    2
  ),
  borehole: JSON.stringify(
    [
      {
        cell_id: 'BAL-C-042',
        depth_m: 85.5,
        lithology: 'High-Grade Braunite Seam',
        assay_grade_pct: 48.6,
        qa_status: 'verified',
      },
    ],
    null,
    2
  ),
  production: JSON.stringify(
    [
      {
        mine_id: 'balaghat',
        period: '2026-09-01',
        planned_tonnes: 45000,
        actual_tonnes: 41800,
        source: 'ERP Weighbridge Logs',
      },
    ],
    null,
    2
  ),
};

export const DataHealth: React.FC = () => {
  const { user, hasRole } = useAuth();
  const queryClient = useQueryClient();

  const [selectedMine, setSelectedMine] = useState('balaghat');
  const [activeTab, setActiveTab] = useState<'telemetry' | 'registry' | 'ingestion'>('telemetry');

  // Ingestion state
  const [ingestType, setIngestType] = useState<'satellite' | 'geology' | 'borehole' | 'production'>('satellite');
  const [ingestPayload, setIngestPayload] = useState<string>(INGEST_TEMPLATES['satellite']);
  const [ingestResult, setIngestResult] = useState<any>(null);
  const [ingestError, setIngestError] = useState<string | null>(null);

  const canIngest = hasRole(['admin', 'geologist', 'planner']);

  // Fetch system summary
  const {
    data: systemHealth,
    refetch: refetchSystem,
  } = useQuery({
    queryKey: ['system-data-health'],
    queryFn: dataHealthApi.getSystemSummary,
    refetchInterval: 30000,
  });

  // Fetch mine health
  const {
    data: mineHealth,
  } = useQuery({
    queryKey: ['mine-data-health', selectedMine],
    queryFn: () => dataHealthApi.getMineHealth(selectedMine),
  });

  // Fetch model registry
  const {
    data: modelRegistry,
    isLoading: isRegistryLoading,
  } = useQuery({
    queryKey: ['model-registry'],
    queryFn: dataHealthApi.getModelRegistry,
  });

  // Ingestion mutation
  const ingestMutation = useMutation({
    mutationFn: async () => {
      setIngestError(null);
      setIngestResult(null);
      let parsed;
      try {
        parsed = JSON.parse(ingestPayload);
      } catch (err: any) {
        throw new Error(`JSON Syntax Error: ${err.message}`);
      }

      if (!Array.isArray(parsed)) {
        parsed = [parsed];
      }

      if (ingestType === 'satellite') return await ingestionApi.ingestSatellite(parsed);
      if (ingestType === 'geology') return await ingestionApi.ingestGeology(parsed);
      if (ingestType === 'borehole') return await ingestionApi.ingestBorehole(parsed);
      if (ingestType === 'production') return await ingestionApi.ingestProduction(parsed);
      throw new Error('Unknown ingest type');
    },
    onSuccess: (data) => {
      setIngestResult(data);
      queryClient.invalidateQueries({ queryKey: ['system-data-health'] });
      queryClient.invalidateQueries({ queryKey: ['mine-data-health', selectedMine] });
    },
    onError: (err: any) => {
      setIngestError(err.message || 'Ingestion request rejected by API');
    },
  });

  const handleTemplateChange = (type: 'satellite' | 'geology' | 'borehole' | 'production') => {
    setIngestType(type);
    setIngestPayload(INGEST_TEMPLATES[type]);
    setIngestError(null);
    setIngestResult(null);
  };

  const isHealthy = systemHealth?.status === 'HEALTHY';

  return (
    <div style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Header Bar */}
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
              DATA HEALTH MONITOR & TELEMETRY
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem' }}>
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.375rem',
                  padding: '0.25rem 0.625rem',
                  borderRadius: '3px',
                  backgroundColor: isHealthy ? 'rgba(62, 107, 99, 0.25)' : 'rgba(217, 164, 65, 0.25)',
                  border: `1px solid ${isHealthy ? 'var(--seam-teal)' : 'var(--risk-high)'}`,
                  color: isHealthy ? '#7BAE8C' : '#E5B869',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                }}
              >
                <Activity size={13} />
                SYSTEM STATUS: {systemHealth?.status || 'INITIALIZING'}
              </span>

              <span
                style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.6875rem',
                  color: 'var(--paper-muted)',
                }}
              >
                Checked:{' '}
                {systemHealth?.checked_at
                  ? new Date(systemHealth.checked_at).toLocaleTimeString()
                  : 'Polling...'}
              </span>
            </div>
          </div>
        </div>

        {/* View Switcher Tabs */}
        <div style={{ display: 'flex', gap: '0.375rem' }}>
          {[
            { id: 'telemetry', label: 'DATABASE & TELEMETRY' },
            { id: 'registry', label: 'ML MODEL REGISTRY' },
            { id: 'ingestion', label: 'MULTI-MODAL INGESTION' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              style={{
                padding: '0.5rem 0.875rem',
                borderRadius: '3px',
                border: '1px solid',
                borderColor: activeTab === tab.id ? 'var(--rust)' : 'var(--hairline)',
                backgroundColor: activeTab === tab.id ? 'var(--surface-3)' : 'var(--surface-2)',
                color: activeTab === tab.id ? 'var(--paper)' : 'var(--paper-dim)',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.75rem',
                fontWeight: 600,
                cursor: 'pointer',
                transition: 'all 0.15s ease',
              }}
            >
              {tab.label}
            </button>
          ))}

          <button
            onClick={() => refetchSystem()}
            style={{
              padding: '0.5rem 0.75rem',
              backgroundColor: 'var(--surface-2)',
              border: '1px solid var(--hairline)',
              borderRadius: '3px',
              color: 'var(--paper)',
              cursor: 'pointer',
            }}
            title="Refresh System Health"
          >
            <RefreshCw size={14} style={{ color: 'var(--paper-muted)' }} />
          </button>
        </div>
      </div>

      {/* TAB 1: TELEMETRY & SYSTEM HEALTH */}
      {activeTab === 'telemetry' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          {/* Key Infrastructure Stat Cards */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
              gap: '1rem',
            }}
          >
            <StatCard
              title="PRIMARY DATABASE"
              value={systemHealth?.database?.connected ? 'ONLINE' : 'OFFLINE'}
              unit={systemHealth?.database?.engine || 'SQLAlchemy'}
              subtitle="Production relational store"
              statusColor={systemHealth?.database?.connected ? '#5C8A6B' : 'var(--risk-critical)'}
              icon={Database}
            />

            <StatCard
              title="REDIS IN-MEMORY CACHE"
              value={systemHealth?.cache?.status?.toUpperCase() || 'FALLBACK'}
              unit={`TTL: ${systemHealth?.cache?.ttl_seconds || 900}s`}
              subtitle="Map tiles & inference caching"
              statusColor={
                systemHealth?.cache?.status === 'connected' ? '#5C8A6B' : 'var(--risk-medium)'
              }
              icon={Server}
            />

            <StatCard
              title="GEOSPATIAL ENGINE"
              value={systemHealth?.environment?.enable_gee ? 'GEE ACTIVE' : 'LOCAL PROXY'}
              subtitle={
                systemHealth?.environment?.use_synthetic
                  ? 'Synthetic Mock Enabled'
                  : 'Live GSI & Sentinel Pipeline'
              }
              statusColor="var(--rust)"
              icon={HardDrive}
            />

            <StatCard
              title="HISTORICAL PREDICTIONS"
              value={
                systemHealth?.predictions_summary?.total !== undefined
                  ? systemHealth.predictions_summary.total.toLocaleString()
                  : '0'
              }
              unit="Inferences"
              subtitle="Logged across Balaghat belt"
              statusColor="var(--seam-teal)"
              icon={Zap}
            />
          </div>

          {/* Database Table Counts & Mine Data Health */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))',
              gap: '1.5rem',
            }}
          >
            {/* Table Counts Card */}
            <div
              style={{
                backgroundColor: 'var(--surface)',
                border: '1px solid var(--hairline)',
                borderRadius: '4px',
                padding: '1.25rem',
                display: 'flex',
                flexDirection: 'column',
                gap: '1rem',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Database size={16} style={{ color: 'var(--rust)' }} />
                <h3
                  style={{
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.8125rem',
                    fontWeight: 700,
                    color: 'var(--paper)',
                    textTransform: 'uppercase',
                    margin: 0,
                  }}
                >
                  DATABASE TABLE ROW COUNTS
                </h3>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                {systemHealth?.database?.table_counts ? (
                  Object.entries(systemHealth.database.table_counts).map(([table, count]) => (
                    <div
                      key={table}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        padding: '0.5rem 0.75rem',
                        backgroundColor: 'var(--surface-2)',
                        border: '1px solid var(--hairline)',
                        borderRadius: '3px',
                      }}
                    >
                      <span
                        style={{
                          fontFamily: 'var(--font-mono)',
                          fontSize: '0.75rem',
                          color: 'var(--paper-dim)',
                        }}
                      >
                        {table}
                      </span>
                      <span
                        style={{
                          fontFamily: 'var(--font-mono)',
                          fontSize: '0.8125rem',
                          fontWeight: 700,
                          color: 'var(--paper)',
                        }}
                      >
                        {count.toLocaleString()}
                      </span>
                    </div>
                  ))
                ) : (
                  <div style={{ color: 'var(--paper-muted)', fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}>
                    Loading table telemetry...
                  </div>
                )}
              </div>
            </div>

            {/* Mine Coverage Telemetry */}
            <div
              style={{
                backgroundColor: 'var(--surface)',
                border: '1px solid var(--hairline)',
                borderRadius: '4px',
                padding: '1.25rem',
                display: 'flex',
                flexDirection: 'column',
                gap: '1rem',
              }}
            >
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '0.5rem',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <Activity size={16} style={{ color: 'var(--seam-teal)' }} />
                  <h3
                    style={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: '0.8125rem',
                      fontWeight: 700,
                      color: 'var(--paper)',
                      textTransform: 'uppercase',
                      margin: 0,
                    }}
                  >
                    FACILITY DATA COVERAGE
                  </h3>
                </div>

                <select
                  value={selectedMine}
                  onChange={(e) => setSelectedMine(e.target.value)}
                  style={{
                    backgroundColor: 'var(--surface-2)',
                    border: '1px solid var(--hairline)',
                    borderRadius: '3px',
                    color: 'var(--paper)',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.75rem',
                    padding: '0.25rem 0.5rem',
                    outline: 'none',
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

              {mineHealth ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
                  {/* Satellite coverage bar */}
                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
                      <span style={{ fontSize: '0.6875rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-dim)' }}>
                        SATELLITE SPECTRAL COVERAGE
                      </span>
                      <span style={{ fontSize: '0.75rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#7BAE8C' }}>
                        {mineHealth.grid.satellite_coverage_pct}% ({mineHealth.grid.satellite_observations_count} cells)
                      </span>
                    </div>
                    <div style={{ width: '100%', height: '6px', backgroundColor: 'var(--surface-2)', borderRadius: '3px', overflow: 'hidden' }}>
                      <div
                        style={{
                          width: `${mineHealth.grid.satellite_coverage_pct}%`,
                          height: '100%',
                          backgroundColor: 'var(--seam-teal)',
                        }}
                      />
                    </div>
                  </div>

                  {/* Geology coverage bar */}
                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
                      <span style={{ fontSize: '0.6875rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-dim)' }}>
                        GSI LITHOLOGY & FAULT FEATURES
                      </span>
                      <span style={{ fontSize: '0.75rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--rust)' }}>
                        {mineHealth.grid.geology_coverage_pct}% ({mineHealth.grid.geology_features_count} cells)
                      </span>
                    </div>
                    <div style={{ width: '100%', height: '6px', backgroundColor: 'var(--surface-2)', borderRadius: '3px', overflow: 'hidden' }}>
                      <div
                        style={{
                          width: `${mineHealth.grid.geology_coverage_pct}%`,
                          height: '100%',
                          backgroundColor: 'var(--rust)',
                        }}
                      />
                    </div>
                  </div>

                  {/* Boreholes & Production Stats */}
                  <div
                    style={{
                      display: 'grid',
                      gridTemplateColumns: '1fr 1fr',
                      gap: '0.75rem',
                      marginTop: '0.25rem',
                    }}
                  >
                    <div style={{ padding: '0.625rem', backgroundColor: 'var(--surface-2)', borderRadius: '3px', border: '1px solid var(--hairline)' }}>
                      <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                        BOREHOLES DRILLED
                      </div>
                      <div style={{ fontSize: '1rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--paper)', marginTop: '0.125rem' }}>
                        {mineHealth.grid.boreholes_count}
                      </div>
                    </div>

                    <div style={{ padding: '0.625rem', backgroundColor: 'var(--surface-2)', borderRadius: '3px', border: '1px solid var(--hairline)' }}>
                      <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                        12-MO HISTORICAL DEPTH
                      </div>
                      <div
                        style={{
                          fontSize: '0.875rem',
                          fontFamily: 'var(--font-mono)',
                          fontWeight: 700,
                          color: mineHealth.operations.has_12_month_history ? '#7BAE8C' : 'var(--risk-high)',
                          marginTop: '0.125rem',
                        }}
                      >
                        {mineHealth.operations.has_12_month_history ? 'COMPLETE (12m+)' : 'PARTIAL'}
                      </div>
                    </div>
                  </div>
                </div>
              ) : (
                <div style={{ color: 'var(--paper-muted)', fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}>
                  Loading facility health data...
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: ML MODEL REGISTRY */}
      {activeTab === 'registry' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div
            style={{
              backgroundColor: 'var(--surface)',
              border: '1px solid var(--hairline)',
              borderRadius: '4px',
              padding: '1.25rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '1rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Cpu size={18} style={{ color: 'var(--rust)' }} />
              <h3
                style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.875rem',
                  fontWeight: 700,
                  color: 'var(--paper)',
                  textTransform: 'uppercase',
                  margin: 0,
                }}
              >
                DEPLOYED MACHINE LEARNING & OPTIMIZATION PIPELINES
              </h3>
            </div>

            {isRegistryLoading ? (
              <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--paper-muted)', fontFamily: 'var(--font-mono)' }}>
                LOADING REGISTERED MODELS...
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {modelRegistry?.registry?.map((model) => (
                  <div
                    key={model.model_id}
                    style={{
                      backgroundColor: 'var(--surface-2)',
                      border: '1px solid var(--hairline)',
                      borderRadius: '4px',
                      padding: '1.25rem',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '0.875rem',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        flexWrap: 'wrap',
                        gap: '0.5rem',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                        <span
                          style={{
                            padding: '0.125rem 0.5rem',
                            backgroundColor: 'rgba(181, 101, 45, 0.2)',
                            border: '1px solid var(--rust)',
                            borderRadius: '2px',
                            color: 'var(--rust)',
                            fontSize: '0.6875rem',
                            fontFamily: 'var(--font-mono)',
                            fontWeight: 700,
                          }}
                        >
                          {model.version}
                        </span>
                        <span
                          style={{
                            fontFamily: 'var(--font-mono)',
                            fontSize: '0.9375rem',
                            fontWeight: 700,
                            color: 'var(--paper)',
                          }}
                        >
                          {model.model_id}
                        </span>
                      </div>

                      <span
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.25rem',
                          padding: '0.125rem 0.5rem',
                          backgroundColor: 'rgba(62, 107, 99, 0.25)',
                          border: '1px solid var(--seam-teal)',
                          borderRadius: '2px',
                          color: '#7BAE8C',
                          fontSize: '0.6875rem',
                          fontFamily: 'var(--font-mono)',
                          fontWeight: 700,
                        }}
                      >
                        <CheckCircle2 size={12} />
                        {model.status.toUpperCase()}
                      </span>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.75rem' }}>
                      <div>
                        <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                          TASK & ALGORITHM
                        </div>
                        <div style={{ fontSize: '0.8125rem', color: 'var(--paper)', fontFamily: 'var(--font-mono)', fontWeight: 600 }}>
                          {model.task} • {model.algorithm}
                        </div>
                      </div>

                      {model.target && (
                        <div>
                          <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                            TARGET PREDICTION
                          </div>
                          <div style={{ fontSize: '0.8125rem', color: 'var(--paper)', fontFamily: 'var(--font-mono)' }}>
                            {model.target}
                          </div>
                        </div>
                      )}

                      {model.explainer && (
                        <div>
                          <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                            XAI INTERPRETABILITY
                          </div>
                          <div style={{ fontSize: '0.8125rem', color: '#7BAE8C', fontFamily: 'var(--font-mono)' }}>
                            {model.explainer}
                          </div>
                        </div>
                      )}
                    </div>

                    {model.safety_constraints && (
                      <div
                        style={{
                          padding: '0.625rem',
                          backgroundColor: 'var(--surface)',
                          border: '1px solid var(--hairline)',
                          borderRadius: '3px',
                          fontSize: '0.75rem',
                          fontFamily: 'var(--font-mono)',
                        }}
                      >
                        <span style={{ color: 'var(--risk-critical)', fontWeight: 700 }}>
                          DGMS REGULATORY SAFETY CONSTRAINTS:
                        </span>{' '}
                        <span style={{ color: 'var(--paper-dim)' }}>
                          {model.safety_constraints.forbidden_parameters.join(', ')} • Synergy:{' '}
                          {model.safety_constraints.synergy_factor}x • Cap:{' '}
                          {model.safety_constraints.recovery_cap_multiplier}x
                        </span>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: MULTI-MODAL DATA INGESTION */}
      {activeTab === 'ingestion' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div
            style={{
              backgroundColor: 'var(--surface)',
              border: '1px solid var(--hairline)',
              borderRadius: '4px',
              padding: '1.25rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '1rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <UploadCloud size={18} style={{ color: 'var(--rust)' }} />
              <h3
                style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.875rem',
                  fontWeight: 700,
                  color: 'var(--paper)',
                  textTransform: 'uppercase',
                  margin: 0,
                }}
              >
                BATCH MULTI-MODAL DATA INGESTION WORKBENCH
              </h3>
            </div>

            {/* Ingest Category Selector */}
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              {[
                { id: 'satellite', label: '1. SATELLITE (SPECTRAL / GEE)' },
                { id: 'geology', label: '2. GEOLOGY & FAULTS (GSI)' },
                { id: 'borehole', label: '3. BOREHOLE ASSAYS' },
                { id: 'production', label: '4. MONTHLY PRODUCTION & LOGS' },
              ].map((btn) => (
                <button
                  key={btn.id}
                  onClick={() => handleTemplateChange(btn.id as any)}
                  style={{
                    padding: '0.5rem 0.875rem',
                    borderRadius: '3px',
                    border: '1px solid',
                    borderColor: ingestType === btn.id ? 'var(--rust)' : 'var(--hairline)',
                    backgroundColor: ingestType === btn.id ? 'var(--surface-3)' : 'var(--surface-2)',
                    color: ingestType === btn.id ? 'var(--paper)' : 'var(--paper-dim)',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.75rem',
                    fontWeight: 600,
                    cursor: 'pointer',
                  }}
                >
                  {btn.label}
                </button>
              ))}
            </div>

            {/* Payload Editor */}
            <div>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  marginBottom: '0.375rem',
                }}
              >
                <label
                  style={{
                    fontSize: '0.6875rem',
                    fontFamily: 'var(--font-mono)',
                    color: 'var(--paper-muted)',
                    textTransform: 'uppercase',
                  }}
                >
                  JSON Payload ({ingestType.toUpperCase()})
                </label>
                <button
                  onClick={() => setIngestPayload(INGEST_TEMPLATES[ingestType])}
                  style={{
                    backgroundColor: 'transparent',
                    border: 'none',
                    color: 'var(--rust)',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.6875rem',
                    cursor: 'pointer',
                    textDecoration: 'underline',
                  }}
                >
                  Reset Sample Template
                </button>
              </div>

              <textarea
                rows={10}
                value={ingestPayload}
                onChange={(e) => setIngestPayload(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.75rem',
                  backgroundColor: 'var(--surface-2)',
                  border: '1px solid var(--hairline)',
                  borderRadius: '4px',
                  color: 'var(--paper)',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.8125rem',
                  outline: 'none',
                }}
              />
            </div>

            {/* Errors / Success Alerts */}
            {ingestError && (
              <div
                style={{
                  padding: '0.75rem',
                  backgroundColor: 'rgba(168, 60, 50, 0.2)',
                  border: '1px solid var(--risk-critical)',
                  borderRadius: '3px',
                  color: '#F87171',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.75rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                }}
              >
                <AlertTriangle size={14} />
                <span>{ingestError}</span>
              </div>
            )}

            {ingestResult && (
              <div
                style={{
                  padding: '0.75rem',
                  backgroundColor: 'rgba(62, 107, 99, 0.25)',
                  border: '1px solid var(--seam-teal)',
                  borderRadius: '3px',
                  color: '#7BAE8C',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.75rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                }}
              >
                <CheckCircle2 size={14} />
                <span>
                  INGESTION SUCCESSFUL: {ingestResult.records_ingested || ingestResult.records_processed || 1} records
                  committed by {ingestResult.ingested_by || ingestResult.processed_by || 'Officer'} at{' '}
                  {new Date(ingestResult.timestamp).toLocaleTimeString()}
                </span>
              </div>
            )}

            {/* Ingestion Submit Button */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.6875rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                Audited Operator: {user?.name || user?.username} ({user?.role.toUpperCase()})
              </span>

              <button
                onClick={() => ingestMutation.mutate()}
                disabled={!canIngest || ingestMutation.isPending}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                  padding: '0.625rem 1.25rem',
                  backgroundColor: canIngest ? 'var(--rust)' : 'var(--surface-3)',
                  border: 'none',
                  borderRadius: '4px',
                  color: canIngest ? '#FFFFFF' : 'var(--paper-muted)',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                  cursor: canIngest && !ingestMutation.isPending ? 'pointer' : 'not-allowed',
                }}
              >
                <UploadCloud size={14} />
                <span>{ingestMutation.isPending ? 'VALIDATING & INGESTING...' : 'COMMIT INGESTION BATCH'}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
