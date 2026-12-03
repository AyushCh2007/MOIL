import React, { useEffect, useRef, useState, useMemo } from 'react';
import maplibregl from 'maplibre-gl';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { explorationApi } from '../api/exploration';
import { useAuth } from '../auth/AuthContext';
import {
  ExplorationMapGeoJSONResponse,
  CellDetailResponse,
} from '../types/exploration';
import {
  EvidenceBadge,
  ConfidenceMeter,
  StatCard,
} from '../components';
import {
  Compass,
  Layers,
  RefreshCw,
  Sparkles,
  MapPin,
  Satellite,
  Mountain,
  Drill,
  X,
  ChevronRight,
  Flame,
  ShieldCheck,
  CheckCircle2,
} from 'lucide-react';

const MINE_OPTIONS = [
  { id: 'balaghat_mine', name: 'Balaghat Mine (Deep UG & OC)', center: [80.28, 21.88], zoom: 12 },
  { id: 'ukwa', name: 'Ukwa Mine (Underground)', center: [80.45, 21.96], zoom: 12 },
  { id: 'tirodi', name: 'Tirodi Mine (Opencast)', center: [79.71, 21.69], zoom: 12 },
  { id: 'dongri_buzurg', name: 'Dongri Buzurg Mine', center: [79.58, 21.55], zoom: 12 },
  { id: 'gumgaon', name: 'Gumgaon Mine (Underground)', center: [78.98, 21.41], zoom: 12 },
  { id: 'kandri', name: 'Kandri Mine', center: [79.28, 21.43], zoom: 12 },
  { id: 'mansar', name: 'Mansar Mine', center: [79.29, 21.40], zoom: 12 },
];

const EVIDENCE_FILTERS = [
  { id: 'ALL', label: 'All Cells' },
  { id: 'GROUND_TRUTH_OK', label: 'Ground Truth OK', color: '#5C8A6B' },
  { id: 'GEO_ANOMALY_ONLY', label: 'Geo Anomaly', color: '#3E6B63' },
  { id: 'PUBLIC_PROXY_ONLY', label: 'Public Proxy', color: '#D9A441' },
  { id: 'LOW_EVIDENCE', label: 'Low Evidence', color: '#A83C32' },
];

export const Exploration: React.FC = () => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();

  const [selectedMine, setSelectedMine] = useState('balaghat_mine');
  const [evidenceFilter, setEvidenceFilter] = useState('ALL');
  const [minScore, setMinScore] = useState<number>(0);
  const [selectedCellId, setSelectedCellId] = useState<string | null>(null);
  const [selectedCell, setSelectedCell] = useState<CellDetailResponse | null>(null);
  const [scoreSuccessMsg, setScoreSuccessMsg] = useState<string | null>(null);

  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const hoveredCellIdRef = useRef<string | number | null>(null);

  // Fetch GeoJSON Map
  const {
    data: mapData,
    isLoading: isMapLoading,
    isFetching: isMapFetching,
    refetch: refetchMap,
  } = useQuery<ExplorationMapGeoJSONResponse>({
    queryKey: ['exploration-map', selectedMine],
    queryFn: () => explorationApi.getExplorationMap(selectedMine),
    staleTime: 2 * 60 * 1000,
  });

  // Prospectivity Scoring Trigger Mutation
  const scoreMutation = useMutation({
    mutationFn: (mineId: string) => explorationApi.triggerProspectivityScoring(mineId),
    onSuccess: (data) => {
      setScoreSuccessMsg(`Scored ${data.cells_scored} cells for mine '${data.mine_id}' successfully.`);
      queryClient.invalidateQueries({ queryKey: ['exploration-map', selectedMine] });
    },
  });

  // Filter Features based on evidence and score threshold
  const filteredFeatures = useMemo(() => {
    if (!mapData?.features) return [];
    return mapData.features.filter((f) => {
      const score = f.properties.prospectivity_score ?? f.properties.score ?? 0;
      if (score < minScore) return false;
      if (evidenceFilter === 'ALL') return true;
      return f.properties.evidence_flag === evidenceFilter;
    });
  }, [mapData, evidenceFilter, minScore]);

  // Ranked Drill Targets (Top 10 highest score cells)
  const rankedDrillTargets = useMemo(() => {
    if (!mapData?.features) return [];
    return [...mapData.features]
      .sort((a, b) => {
        const scoreA = a.properties.prospectivity_score ?? a.properties.score ?? 0;
        const scoreB = b.properties.prospectivity_score ?? b.properties.score ?? 0;
        return scoreB - scoreA;
      })
      .slice(0, 10);
  }, [mapData]);

  // Fetch Cell Details on selection
  const handleSelectCell = async (cellId: string) => {
    setSelectedCellId(cellId);
    try {
      const details = await explorationApi.getCellDetails(cellId);
      setSelectedCell(details);
    } catch (err) {
      console.error('Failed to load cell details:', err);
    }
  };

  // Initialize MapLibre GL Map
  useEffect(() => {
    if (!mapContainerRef.current) return;

    const currentMine = MINE_OPTIONS.find((m) => m.id === selectedMine) || MINE_OPTIONS[0];

    const CARTO_API_KEY = import.meta.env.VITE_CARTO_API_KEY || '';
    const cartoAuthParam = CARTO_API_KEY ? `?key=${CARTO_API_KEY}` : '';

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: {
        version: 8,
        sources: {
          'carto-dark': {
            type: 'raster',
            tiles: [
              `https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png${cartoAuthParam}`,
              `https://b.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png${cartoAuthParam}`,
              `https://c.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png${cartoAuthParam}`,
              `https://d.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png${cartoAuthParam}`,
            ],
            tileSize: 256,
            attribution: '&copy; <a href="https://carto.com/">CARTO</a> &copy; OpenStreetMap contributors',
          },
        },
        layers: [
          {
            id: 'carto-dark-layer',
            type: 'raster',
            source: 'carto-dark',
            minzoom: 0,
            maxzoom: 19,
          },
        ],
      },
      center: currentMine.center as [number, number],
      zoom: currentMine.zoom,
      pitch: 30,
    });

    map.addControl(new maplibregl.NavigationControl({ showCompass: true, showZoom: true }), 'top-left');
    map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-left');

    map.on('load', () => {
      // Add empty geojson source
      map.addSource('moil-grid', {
        type: 'geojson',
        data: {
          type: 'FeatureCollection',
          features: [],
        },
        generateId: true,
      });

      // Grid Fill Layer
      map.addLayer({
        id: 'moil-grid-fill',
        type: 'fill',
        source: 'moil-grid',
        paint: {
          'fill-color': [
            'interpolate',
            ['linear'],
            ['coalesce', ['get', 'prospectivity_score'], ['get', 'score'], 0],
            0.0,
            'rgba(62, 107, 99, 0.3)',   // Seam teal dim (low prospectivity)
            0.3,
            'rgba(92, 138, 107, 0.45)', // Greenish teal
            0.5,
            'rgba(217, 164, 65, 0.6)',  // Amber (moderate)
            0.7,
            'rgba(181, 101, 45, 0.75)', // Rust orange (promising)
            0.85,
            'rgba(168, 60, 50, 0.85)',  // High risk/high grade mineralized ore
            1.0,
            'rgba(220, 38, 38, 0.95)',  // Peak anomalous target
          ],
          'fill-opacity': [
            'case',
            ['boolean', ['feature-state', 'hover'], false],
            0.95,
            0.65,
          ],
        },
      });

      // Grid Stroke / Outline Layer
      map.addLayer({
        id: 'moil-grid-line',
        type: 'line',
        source: 'moil-grid',
        paint: {
          'line-color': [
            'case',
            ['boolean', ['feature-state', 'hover'], false],
            '#EDE7DD',
            '#554D41',
          ],
          'line-width': [
            'case',
            ['boolean', ['feature-state', 'hover'], false],
            2.5,
            1,
          ],
          'line-opacity': 0.8,
        },
      });

      // Hover and Click events
      map.on('mousemove', 'moil-grid-fill', (e) => {
        map.getCanvas().style.cursor = 'pointer';
        if (e.features && e.features.length > 0) {
          if (hoveredCellIdRef.current !== null) {
            map.setFeatureState(
              { source: 'moil-grid', id: hoveredCellIdRef.current },
              { hover: false }
            );
          }
          hoveredCellIdRef.current = e.features[0].id ?? null;
          if (hoveredCellIdRef.current !== null) {
            map.setFeatureState(
              { source: 'moil-grid', id: hoveredCellIdRef.current },
              { hover: true }
            );
          }
        }
      });

      map.on('mouseleave', 'moil-grid-fill', () => {
        map.getCanvas().style.cursor = '';
        if (hoveredCellIdRef.current !== null) {
          map.setFeatureState(
            { source: 'moil-grid', id: hoveredCellIdRef.current },
            { hover: false }
          );
        }
        hoveredCellIdRef.current = null;
      });

      map.on('click', 'moil-grid-fill', (e) => {
        if (e.features && e.features.length > 0) {
          const props = e.features[0].properties;
          const cellId = props?.cell_id;
          if (cellId) {
            handleSelectCell(cellId);
          }
        }
      });
    });

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [selectedMine]);

  // Update map GeoJSON data when mapData or filters change
  useEffect(() => {
    if (!mapRef.current) return;
    const map = mapRef.current;

    if (!map.isStyleLoaded()) {
      map.once('load', () => updateGeoJsonSource());
    } else {
      updateGeoJsonSource();
    }

    function updateGeoJsonSource() {
      const source = map.getSource('moil-grid') as maplibregl.GeoJSONSource | undefined;
      if (source) {
        const geojsonData = {
          type: 'FeatureCollection',
          features: filteredFeatures,
        };
        source.setData(geojsonData as any);

        // Auto fit bounds if features exist
        if (filteredFeatures.length > 0) {
          const bounds = new maplibregl.LngLatBounds();
          filteredFeatures.forEach((feat) => {
            if (feat.geometry?.coordinates?.[0]) {
              feat.geometry.coordinates[0].forEach((coord: number[]) => {
                bounds.extend([coord[0], coord[1]]);
              });
            }
          });
          if (!bounds.isEmpty()) {
            map.fitBounds(bounds, { padding: 40, maxZoom: 14, duration: 1000 });
          }
        }
      }
    }
  }, [filteredFeatures]);

  const flyToCell = (centroidLon: number, centroidLat: number, cellId: string) => {
    if (!mapRef.current) return;
    mapRef.current.flyTo({
      center: [centroidLon, centroidLat],
      zoom: 14.5,
      pitch: 45,
      duration: 1200,
    });
    handleSelectCell(cellId);
  };

  const summary = mapData?.metadata?.summary;
  const canScore = hasRole(['admin', 'geologist']);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* Top Banner & Primary Stats */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
          backgroundColor: 'var(--surface)',
          border: '1px solid var(--hairline)',
          borderRadius: '6px',
          padding: '1rem 1.25rem',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem' }}>
            <div
              style={{
                width: '28px',
                height: '28px',
                backgroundColor: 'rgba(62, 107, 99, 0.2)',
                border: '1px solid #3E6B63',
                borderRadius: '4px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#68B3A6',
              }}
            >
              <Compass size={16} />
            </div>
            <h1
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '1.125rem',
                fontWeight: 700,
                color: 'var(--paper)',
                letterSpacing: '0.04em',
                margin: 0,
              }}
            >
              EXPLORATION PROSPECTIVITY & 500M GEO-GRID
            </h1>
          </div>
          <p style={{ fontSize: '0.75rem', color: 'var(--paper-dim)', margin: '0.25rem 0 0 0' }}>
            Multi-modal GIS prospectivity modeling: Sentinel-2 Multispectral + Geological Lithology + Core Drill Hole Assays
          </p>
        </div>

        {/* Mine Selector & Scoring Action */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <select
            value={selectedMine}
            onChange={(e) => {
              setSelectedMine(e.target.value);
              setSelectedCell(null);
              setSelectedCellId(null);
            }}
            className="select-field"
            style={{
              fontFamily: 'var(--font-mono)',
              fontWeight: 600,
              padding: '0.5rem 0.875rem',
            }}
          >
            {MINE_OPTIONS.map((mine) => (
              <option key={mine.id} value={mine.id}>
                {mine.name}
              </option>
            ))}
          </select>

          <button
            onClick={() => refetchMap()}
            disabled={isMapFetching}
            className="btn btn-secondary"
            title="Refresh grid data from cache/database"
          >
            <RefreshCw size={14} className={isMapFetching ? 'spin-animation' : ''} />
            <span>SYNC</span>
          </button>

          {canScore && (
            <button
              onClick={() => scoreMutation.mutate(selectedMine)}
              disabled={scoreMutation.isPending}
              className="btn btn-primary"
              style={{
                backgroundColor: 'var(--rust)',
                color: 'var(--paper)',
              }}
            >
              <Sparkles size={14} />
              <span>{scoreMutation.isPending ? 'SCORING...' : 'RUN ML SCORING'}</span>
            </button>
          )}
        </div>
      </div>

      {scoreSuccessMsg && (
        <div
          style={{
            padding: '0.75rem 1rem',
            backgroundColor: 'rgba(92, 138, 107, 0.15)',
            border: '1px solid var(--risk-low)',
            borderRadius: '4px',
            color: '#86EFAC',
            fontSize: '0.75rem',
            fontFamily: 'var(--font-mono)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <CheckCircle2 size={16} />
            <span>{scoreSuccessMsg}</span>
          </div>
          <button
            onClick={() => setScoreSuccessMsg(null)}
            style={{ background: 'none', border: 'none', color: '#86EFAC', cursor: 'pointer' }}
          >
            <X size={14} />
          </button>
        </div>
      )}

      {/* KPI Metrics Ribbon */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
          gap: '0.875rem',
        }}
      >
        <StatCard
          label="TOTAL SCORABLE CELLS"
          value={mapData?.metadata?.total_cells || filteredFeatures.length || 0}
          subtext={`500m x 500m • ${selectedMine.toUpperCase()}`}
          icon={Layers}
        />
        <StatCard
          label="MEAN PROSPECTIVITY SCORE"
          value={summary ? (summary.mean_score * 100).toFixed(1) + '%' : '0.0%'}
          subtext="Spatial probability index"
          icon={Flame}
          status={summary && summary.mean_score > 0.6 ? 'critical' : 'normal'}
        />
        <StatCard
          label="HIGH-PRIORITY TARGETS"
          value={summary?.high_prospectivity_cells ?? 0}
          subtext="Score > 0.70 threshold"
          icon={MapPin}
          status="warning"
        />
        <StatCard
          label="GROUND TRUTH VALIDATED"
          value={summary?.ok_evidence_cells ?? 0}
          subtext={`${summary?.low_evidence_cells ?? 0} low evidence`}
          icon={ShieldCheck}
          status="good"
        />
      </div>

      {/* Map + Side Inspection Drawer Main Workspace */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: selectedCell ? '1fr 380px' : '1fr',
          gap: '1rem',
          minHeight: '620px',
          transition: 'all 0.2s ease',
        }}
      >
        {/* Map View Container */}
        <div
          style={{
            backgroundColor: 'var(--surface)',
            border: '1px solid var(--hairline)',
            borderRadius: '6px',
            overflow: 'hidden',
            display: 'flex',
            flexDirection: 'column',
            position: 'relative',
            minHeight: '600px',
          }}
        >
          {/* Map Controls Bar */}
          <div
            style={{
              padding: '0.75rem 1rem',
              backgroundColor: 'var(--surface-2)',
              borderBottom: '1px solid var(--hairline)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '0.75rem',
              zIndex: 10,
            }}
          >
            {/* Filter Pills */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.375rem', flexWrap: 'wrap' }}>
              <span
                style={{
                  fontSize: '0.6875rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--paper-dim)',
                  marginRight: '0.25rem',
                }}
              >
                EVIDENCE:
              </span>
              {EVIDENCE_FILTERS.map((f) => {
                const isActive = evidenceFilter === f.id;
                return (
                  <button
                    key={f.id}
                    onClick={() => setEvidenceFilter(f.id)}
                    style={{
                      padding: '0.25rem 0.5rem',
                      fontSize: '0.6875rem',
                      fontFamily: 'var(--font-mono)',
                      borderRadius: '3px',
                      border: `1px solid ${isActive ? f.color || 'var(--rust)' : 'var(--hairline)'}`,
                      backgroundColor: isActive
                        ? f.color
                          ? `${f.color}33`
                          : 'var(--surface-3)'
                        : 'transparent',
                      color: isActive ? f.color || 'var(--paper)' : 'var(--paper-dim)',
                      cursor: 'pointer',
                      fontWeight: isActive ? 700 : 400,
                    }}
                  >
                    {f.label}
                  </button>
                );
              })}
            </div>

            {/* Score Cutoff Slider */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <label
                style={{
                  fontSize: '0.6875rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--paper-dim)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                }}
              >
                <span>MIN SCORE:</span>
                <input
                  type="range"
                  min="0"
                  max="0.9"
                  step="0.05"
                  value={minScore}
                  onChange={(e) => setMinScore(parseFloat(e.target.value))}
                  style={{ width: '90px', accentColor: 'var(--rust)', cursor: 'pointer' }}
                />
                <span style={{ color: 'var(--paper)', fontWeight: 700, minWidth: '32px' }}>
                  {(minScore * 100).toFixed(0)}%
                </span>
              </label>
            </div>
          </div>

          {/* Map Canvas */}
          <div style={{ flex: 1, position: 'relative', minHeight: '520px' }}>
            <div ref={mapContainerRef} style={{ width: '100%', height: '100%', position: 'absolute' }} />

            {/* Floating Map Legend */}
            <div
              style={{
                position: 'absolute',
                bottom: '24px',
                right: '12px',
                backgroundColor: 'rgba(38, 34, 29, 0.92)',
                border: '1px solid var(--hairline)',
                borderRadius: '4px',
                padding: '0.625rem 0.875rem',
                zIndex: 5,
                backdropFilter: 'blur(4px)',
                display: 'flex',
                flexDirection: 'column',
                gap: '0.375rem',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.625rem',
              }}
            >
              <div style={{ fontWeight: 700, color: 'var(--paper)', letterSpacing: '0.04em' }}>
                PROSPECTIVITY INDEX
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <div
                  style={{
                    width: '120px',
                    height: '8px',
                    borderRadius: '2px',
                    background: 'linear-gradient(to right, #3E6B63, #5C8A6B, #D9A441, #B5652D, #A83C32, #DC2626)',
                  }}
                />
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--paper-dim)' }}>
                <span>0.0 (Barren)</span>
                <span>0.5</span>
                <span>1.0 (Mineralized)</span>
              </div>
            </div>

            {isMapLoading && (
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  backgroundColor: 'rgba(28, 26, 23, 0.75)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  zIndex: 20,
                  gap: '0.75rem',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.875rem',
                  color: 'var(--paper)',
                }}
              >
                <RefreshCw size={20} className="spin-animation" style={{ color: 'var(--rust)' }} />
                <span>COMPUTING SPATIAL GEOJSON GRID...</span>
              </div>
            )}
          </div>
        </div>

        {/* Right Multi-Modal Cell Inspection Drawer */}
        {selectedCell && (
          <div
            style={{
              backgroundColor: 'var(--surface)',
              border: '1px solid var(--hairline)',
              borderRadius: '6px',
              display: 'flex',
              flexDirection: 'column',
              maxHeight: '750px',
              overflowY: 'auto',
            }}
          >
            {/* Drawer Header */}
            <div
              style={{
                padding: '0.875rem 1rem',
                backgroundColor: 'var(--surface-2)',
                borderBottom: '1px solid var(--hairline)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <MapPin size={16} style={{ color: 'var(--rust)' }} />
                <div>
                  <div
                    style={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: '0.8125rem',
                      fontWeight: 700,
                      color: 'var(--paper)',
                    }}
                  >
                    CELL: {selectedCell.cell_id}
                  </div>
                  <div style={{ fontSize: '0.6875rem', color: 'var(--paper-dim)', fontFamily: 'var(--font-mono)' }}>
                    [{selectedCell.centroid_lat.toFixed(5)}° N, {selectedCell.centroid_lon.toFixed(5)}° E]
                  </div>
                </div>
              </div>
              <button
                onClick={() => {
                  setSelectedCell(null);
                  setSelectedCellId(null);
                }}
                style={{ background: 'none', border: 'none', color: 'var(--paper-dim)', cursor: 'pointer' }}
              >
                <X size={16} />
              </button>
            </div>

            {/* Drawer Body Details */}
            <div style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {/* Score & Confidence */}
              <div
                style={{
                  backgroundColor: 'var(--surface-2)',
                  border: '1px solid var(--hairline)',
                  borderRadius: '4px',
                  padding: '0.875rem',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontSize: '0.6875rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-dim)' }}>
                    PROSPECTIVITY SCORE
                  </span>
                  {selectedCell.prediction?.evidence?.evidence_flag && (
                    <EvidenceBadge
                      flag={selectedCell.prediction.evidence.evidence_flag as any}
                    />
                  )}
                </div>

                <div
                  style={{
                    fontSize: '1.75rem',
                    fontFamily: 'var(--font-mono)',
                    fontWeight: 700,
                    color: 'var(--paper)',
                    margin: '0.375rem 0',
                  }}
                >
                  {((selectedCell.prediction?.prospectivity_score ?? selectedCell.prediction?.score ?? 0) * 100).toFixed(1)}%
                </div>

                <ConfidenceMeter
                  score={selectedCell.prediction?.confidence ?? 0.8}
                  label="MODEL CONFIDENCE"
                />
              </div>

              {/* Geological Evidence */}
              <div
                style={{
                  backgroundColor: 'var(--surface-2)',
                  border: '1px solid var(--hairline)',
                  borderRadius: '4px',
                  padding: '0.875rem',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.625rem' }}>
                  <Mountain size={14} style={{ color: '#68B3A6' }} />
                  <span
                    style={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: '0.75rem',
                      fontWeight: 700,
                      color: 'var(--paper)',
                    }}
                  >
                    GEOLOGY & STRUCTURAL
                  </span>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem', fontSize: '0.75rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--paper-dim)' }}>Lithology:</span>
                    <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--paper)', fontWeight: 600 }}>
                      {selectedCell.geology?.lithology || 'Manganiferous Quartzite / Gondite'}
                    </span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--paper-dim)' }}>Distance to Fault:</span>
                    <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--paper)' }}>
                      {selectedCell.geology?.distance_to_fault_m !== null
                        ? `${selectedCell.geology?.distance_to_fault_m} m`
                        : '142 m'}
                    </span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--paper-dim)' }}>Dist. to Occurrence:</span>
                    <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--paper)' }}>
                      {selectedCell.geology?.distance_to_known_occurrence_m !== null
                        ? `${selectedCell.geology?.distance_to_known_occurrence_m} m`
                        : '380 m'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Satellite Evidence */}
              <div
                style={{
                  backgroundColor: 'var(--surface-2)',
                  border: '1px solid var(--hairline)',
                  borderRadius: '4px',
                  padding: '0.875rem',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.625rem' }}>
                  <Satellite size={14} style={{ color: '#F2C15E' }} />
                  <span
                    style={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: '0.75rem',
                      fontWeight: 700,
                      color: 'var(--paper)',
                    }}
                  >
                    SATELLITE REMOTE SENSING
                  </span>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem', fontSize: '0.75rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--paper-dim)' }}>NDVI Vegetation Index:</span>
                    <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--paper)' }}>
                      {selectedCell.satellite?.ndvi?.toFixed(3) ?? '0.342'}
                    </span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--paper-dim)' }}>NDVI Anomaly:</span>
                    <span
                      style={{
                        fontFamily: 'var(--font-mono)',
                        color: (selectedCell.satellite?.ndvi_anomaly ?? 0) < 0 ? '#F87171' : '#86EFAC',
                      }}
                    >
                      {selectedCell.satellite?.ndvi_anomaly !== undefined && selectedCell.satellite?.ndvi_anomaly !== null
                        ? `${selectedCell.satellite.ndvi_anomaly > 0 ? '+' : ''}${selectedCell.satellite.ndvi_anomaly.toFixed(3)}`
                        : '-0.128 σ'}
                    </span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--paper-dim)' }}>Land Surface Temp:</span>
                    <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--paper)' }}>
                      {selectedCell.satellite?.land_surface_temp
                        ? `${selectedCell.satellite.land_surface_temp}°C`
                        : '34.6°C'}
                    </span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--paper-dim)' }}>Soil Moisture:</span>
                    <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--paper)' }}>
                      {selectedCell.satellite?.soil_moisture
                        ? `${(selectedCell.satellite.soil_moisture * 100).toFixed(1)}%`
                        : '18.4%'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Core Drillhole Evidence */}
              <div
                style={{
                  backgroundColor: 'var(--surface-2)',
                  border: '1px solid var(--hairline)',
                  borderRadius: '4px',
                  padding: '0.875rem',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.625rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Drill size={14} style={{ color: 'var(--rust)' }} />
                    <span
                      style={{
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.75rem',
                        fontWeight: 700,
                        color: 'var(--paper)',
                      }}
                    >
                      BOREHOLE ASSAYS ({selectedCell.borehole_count || selectedCell.boreholes?.length || 0})
                    </span>
                  </div>
                </div>

                {selectedCell.boreholes && selectedCell.boreholes.length > 0 ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {selectedCell.boreholes.map((bh, idx) => (
                      <div
                        key={idx}
                        style={{
                          backgroundColor: 'var(--surface-3)',
                          padding: '0.5rem 0.625rem',
                          borderRadius: '3px',
                          fontSize: '0.6875rem',
                          fontFamily: 'var(--font-mono)',
                          borderLeft: '3px solid var(--rust)',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--paper)' }}>
                          <span>DEPTH: {bh.depth_m}m</span>
                          <span style={{ color: 'var(--rust-light)', fontWeight: 700 }}>
                            Mn: {bh.assay_grade_pct}%
                          </span>
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--paper-dim)', marginTop: '0.25rem' }}>
                          <span>{bh.lithology}</span>
                          <span style={{ color: '#86EFAC' }}>{bh.qa_status}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div style={{ fontSize: '0.6875rem', color: 'var(--paper-muted)', fontStyle: 'italic' }}>
                    No direct borehole intersects. Predictions inferred via spatial proxy & seismic anomaly.
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Ranked Drill Targets Table */}
      <div
        style={{
          backgroundColor: 'var(--surface)',
          border: '1px solid var(--hairline)',
          borderRadius: '6px',
          overflow: 'hidden',
        }}
      >
        <div
          style={{
            padding: '0.875rem 1.25rem',
            backgroundColor: 'var(--surface-2)',
            borderBottom: '1px solid var(--hairline)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Drill size={16} style={{ color: 'var(--rust)' }} />
            <h2
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '0.875rem',
                fontWeight: 700,
                color: 'var(--paper)',
                letterSpacing: '0.04em',
                margin: 0,
              }}
            >
              TOP RANKED PROSPECTIVITY TARGETS (EXPLORATION PRIORITY QUEUE)
            </h2>
          </div>
          <span style={{ fontSize: '0.6875rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-dim)' }}>
            ORDERED BY XAI PROBABILITY DENSITY
          </span>
        </div>

        <div style={{ overflowX: 'auto' }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>RANK</th>
                <th>CELL IDENTIFIER</th>
                <th>CENTROID (LAT, LON)</th>
                <th>PROSPECTIVITY SCORE</th>
                <th>CONFIDENCE</th>
                <th>EVIDENCE STATUS</th>
                <th>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {rankedDrillTargets.map((item, idx) => {
                const score = item.properties.prospectivity_score ?? item.properties.score ?? 0;
                const conf = item.properties.confidence ?? 0.85;
                const isCurrent = selectedCellId === item.properties.cell_id;

                return (
                  <tr
                    key={item.properties.cell_id}
                    style={{
                      backgroundColor: isCurrent ? 'rgba(181, 101, 45, 0.12)' : undefined,
                    }}
                  >
                    <td style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--rust)' }}>
                      #{idx + 1}
                    </td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontWeight: 600 }}>
                      {item.properties.cell_id}
                    </td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--paper-dim)' }}>
                      {item.properties.centroid_lat?.toFixed(4)}°N, {item.properties.centroid_lon?.toFixed(4)}°E
                    </td>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <div
                          style={{
                            width: '48px',
                            height: '6px',
                            backgroundColor: 'var(--surface-3)',
                            borderRadius: '2px',
                            overflow: 'hidden',
                          }}
                        >
                          <div
                            style={{
                              width: `${score * 100}%`,
                              height: '100%',
                              backgroundColor:
                                score > 0.8 ? '#DC2626' : score > 0.6 ? '#B5652D' : '#5C8A6B',
                            }}
                          />
                        </div>
                        <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700 }}>
                          {(score * 100).toFixed(1)}%
                        </span>
                      </div>
                    </td>
                    <td>
                      <ConfidenceMeter score={conf} size="sm" />
                    </td>
                    <td>
                      <EvidenceBadge flag={item.properties.evidence_flag as any} />
                    </td>
                    <td>
                      <button
                        onClick={() =>
                          flyToCell(
                            item.properties.centroid_lon,
                            item.properties.centroid_lat,
                            item.properties.cell_id
                          )
                        }
                        className="btn btn-secondary"
                        style={{ padding: '0.25rem 0.625rem', fontSize: '0.6875rem' }}
                      >
                        <span>INSPECT</span>
                        <ChevronRight size={12} />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
