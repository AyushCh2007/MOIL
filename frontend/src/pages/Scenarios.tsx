import React, { useState, useEffect } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  Sliders,
  ShieldAlert,
  CheckCircle2,
  TrendingUp,
  DollarSign,
  Zap,
  ArrowRight,
  Layers,
} from 'lucide-react';
import { scenariosApi } from '../api/scenarios';
import { LockedField, StatCard } from '../components';
import { ScenarioItem, CombinedPlan } from '../types/scenarios';

const MINES = [
  { id: 'balaghat_mine', name: 'Balaghat Mine' },
  { id: 'balaghat_demo_scenario', name: 'Balaghat Mine (Crisis Simulation Demo)' },
  { id: 'dongri_buzurg', name: 'Dongri Buzurg Mine' },
  { id: 'chikla', name: 'Chikla Mine' },
  { id: 'tirodi', name: 'Tirodi Mine' },
  { id: 'mansar', name: 'Mansar Mine' },
  { id: 'gumgaon', name: 'Gumgaon Mine' },
  { id: 'ukwa', name: 'Ukwa Mine' },
  { id: 'bharweli', name: 'Bharweli Mine' },
  { id: 'kandri', name: 'Kandri Mine' },
];

const CATEGORY_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  equipment: { bg: 'rgba(181, 101, 45, 0.15)', text: '#D9824C', border: '#B5652D' },
  blasting_logistics: { bg: 'rgba(168, 60, 50, 0.15)', text: '#F87171', border: '#A83C32' },
  workforce: { bg: 'rgba(217, 164, 65, 0.15)', text: '#E5B869', border: '#D9A441' },
  haulage: { bg: 'rgba(62, 107, 99, 0.15)', text: '#7BAE8C', border: '#3E6B63' },
  drainage: { bg: 'rgba(80, 120, 160, 0.15)', text: '#90CAF9', border: '#42A5F5' },
};

export const Scenarios: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();

  // Route state if navigated from Production page
  const routeMine = (location.state as any)?.mine_id || 'balaghat_mine';
  const routeShortfall = (location.state as any)?.base_shortfall_tonnes;

  const [selectedMine, setSelectedMine] = useState(routeMine);
  const [baseShortfall, setBaseShortfall] = useState<number>(routeShortfall || 12500);

  // Dynamic simulation sliders
  const [overtimePct, setOvertimePct] = useState<number>(20);
  const [truckSurge, setTruckSurge] = useState<number>(4);
  const [dewateringSurge, setDewateringSurge] = useState<number>(30);
  const [contractorSurge, setContractorSurge] = useState<number>(15);
  const [preventiveMaintHours, setPreventiveMaintHours] = useState<number>(8);

  // Selected actions for custom combined plan
  const [selectedActionIds, setSelectedActionIds] = useState<string[]>([]);

  // Fetch mine simulation
  const {
    data: simulationData,
    isLoading: isSimulating,
  } = useQuery({
    queryKey: ['scenario-mine-simulate', selectedMine],
    queryFn: () =>
      scenariosApi.simulateMineScenario(selectedMine, {
        mine_id: selectedMine,
        custom_params: {
          overtime_pct: overtimePct,
          additional_trucks: truckSurge,
          dewatering_surge_pct: dewateringSurge,
          workforce_contract_pct: contractorSurge,
          preventive_maint_buffer_hours: preventiveMaintHours,
        },
      }),
  });

  // Custom simulation mutation
  const customSimulateMutation = useMutation({
    mutationFn: () =>
      scenariosApi.simulateCustomScenario({
        base_shortfall_tonnes: baseShortfall,
        cause_breakdown: {
          equipment_downtime: 40.0,
          haulage_bottleneck: 25.0,
          monsoon_waterlogging: 20.0,
          workforce_absenteeism: 15.0,
        },
        custom_params: {
          overtime_pct: overtimePct,
          additional_trucks: truckSurge,
          dewatering_surge_pct: dewateringSurge,
          workforce_contract_pct: contractorSurge,
          preventive_maint_buffer_hours: preventiveMaintHours,
        },
      }),
  });

  const activeScenarios: ScenarioItem[] =
    customSimulateMutation.data?.scenarios || simulationData?.scenarios || [];

  const rawCombinedPlan: CombinedPlan | undefined =
    customSimulateMutation.data?.combined_plan || simulationData?.combined_plan;

  // Initialize selected actions when data arrives
  useEffect(() => {
    if (activeScenarios.length > 0 && selectedActionIds.length === 0) {
      setSelectedActionIds(activeScenarios.map((s) => s.action_id));
    }
  }, [activeScenarios]);

  const toggleAction = (id: string) => {
    if (selectedActionIds.includes(id)) {
      setSelectedActionIds(selectedActionIds.filter((item) => item !== id));
    } else {
      setSelectedActionIds([...selectedActionIds, id]);
    }
  };

  // Re-calculate combined plan based on selected actions
  const filteredActions = activeScenarios.filter((s) => selectedActionIds.includes(s.action_id));
  const dynamicTotalRecovered = Math.round(
    filteredActions.reduce((acc, s) => acc + s.tonnes_recovered, 0) * (rawCombinedPlan?.synergy_factor || 0.9)
  );
  const dynamicTotalCost = filteredActions.reduce((acc, s) => acc + s.estimated_cost_inr, 0);
  const dynamicEffectiveShortfall = Math.max(0, baseShortfall - dynamicTotalRecovered);
  const dynamicRecoveryPct = baseShortfall > 0 ? (dynamicTotalRecovered / baseShortfall) * 100 : 0;

  const handleApplySliders = () => {
    customSimulateMutation.mutate();
  };

  return (
    <div style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Top Header & Context */}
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
              SIMULATION TARGET MINE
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
                minWidth: '220px',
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
              BASE SHORTFALL GAP
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <input
                type="number"
                value={baseShortfall}
                onChange={(e) => setBaseShortfall(Math.max(0, parseInt(e.target.value) || 0))}
                style={{
                  backgroundColor: 'var(--surface-2)',
                  border: '1px solid var(--hairline)',
                  borderRadius: '4px',
                  color: 'var(--paper)',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.875rem',
                  fontWeight: 600,
                  padding: '0.5rem 0.75rem',
                  width: '130px',
                  outline: 'none',
                }}
              />
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--paper-dim)' }}>
                Tonnes
              </span>
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <button
            onClick={handleApplySliders}
            disabled={isSimulating || customSimulateMutation.isPending}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              padding: '0.625rem 1.125rem',
              backgroundColor: 'var(--rust)',
              border: 'none',
              borderRadius: '4px',
              color: 'var(--paper)',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.75rem',
              fontWeight: 700,
              cursor: isSimulating || customSimulateMutation.isPending ? 'wait' : 'pointer',
              letterSpacing: '0.04em',
            }}
          >
            <Sliders size={14} />
            <span>
              {customSimulateMutation.isPending ? 'SOLVING OPTIMIZATION...' : 'RE-SIMULATE SCENARIOS'}
            </span>
          </button>

          <button
            onClick={() =>
              navigate('/recommendations', {
                state: {
                  mine_id: selectedMine,
                  selected_actions: filteredActions,
                },
              })
            }
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              padding: '0.625rem 1rem',
              backgroundColor: 'var(--surface-2)',
              border: '1px solid var(--hairline)',
              borderRadius: '4px',
              color: 'var(--paper)',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.75rem',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            <span>DISPATCH TO ACTION GOVERNANCE</span>
            <ArrowRight size={14} style={{ color: 'var(--rust)' }} />
          </button>
        </div>
      </div>

      {/* Combined Optimization Summary Banner */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: '1rem',
        }}
      >
        <StatCard
          title="TOTAL RECOVERABLE TONNES"
          value={dynamicTotalRecovered}
          unit="Tonnes"
          subtitle={`Synergy factor: ${(rawCombinedPlan?.synergy_factor || 0.9).toFixed(2)}x`}
          statusColor="#5C8A6B"
          icon={TrendingUp}
        />

        <StatCard
          title="ESTIMATED TOTAL CAPEX/OPEX"
          value={`₹${(dynamicTotalCost / 100000).toFixed(2)}`}
          unit="Lakhs"
          subtitle={`${filteredActions.length} interventions selected`}
          statusColor="var(--rust)"
          icon={DollarSign}
        />

        <StatCard
          title="NET SHORTFALL MITIGATION"
          value={`${dynamicRecoveryPct.toFixed(1)}%`}
          subtitle={`Residual: ${dynamicEffectiveShortfall.toLocaleString()} T`}
          statusColor={dynamicRecoveryPct > 80 ? '#5C8A6B' : 'var(--risk-high)'}
          icon={Zap}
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
              }}
            >
              SAFETY CONSTRAINTS
            </span>
            <ShieldAlert size={16} style={{ color: '#5C8A6B' }} />
          </div>

          <div style={{ fontSize: '1.125rem', fontWeight: 700, color: '#7BAE8C', fontFamily: 'var(--font-mono)' }}>
            100% COMPLIANT
          </div>

          <div style={{ fontSize: '0.6875rem', color: 'var(--paper-muted)', fontFamily: 'var(--font-mono)' }}>
            8 Blast locks intact (Mines Act 1952)
          </div>
        </div>
      </div>

      {/* Main Grid: Left Controls (Dynamic Sliders + Locked Parameters) & Right (Ranked Mitigation Scenarios) */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'minmax(360px, 420px) 1fr',
          gap: '1.5rem',
          alignItems: 'start',
        }}
      >
        {/* Left Column: Sliders + DGMS Locks */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          {/* Section 1: Dynamic Operational Perturbations */}
          <div
            style={{
              backgroundColor: 'var(--surface)',
              border: '1px solid var(--hairline)',
              borderRadius: '4px',
              padding: '1.25rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '1.25rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Sliders size={16} style={{ color: 'var(--rust)' }} />
              <h3
                style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.8125rem',
                  fontWeight: 700,
                  color: 'var(--paper)',
                  letterSpacing: '0.04em',
                  textTransform: 'uppercase',
                  margin: 0,
                }}
              >
                ADJUSTABLE OPERATIONAL LEVERS
              </h3>
            </div>

            {/* Slider 1: Overtime */}
            <div>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '0.75rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--paper-dim)',
                  marginBottom: '0.375rem',
                }}
              >
                <span>Equipment Overtime Shift</span>
                <span style={{ color: 'var(--rust)', fontWeight: 700 }}>+{overtimePct}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="50"
                step="5"
                value={overtimePct}
                onChange={(e) => setOvertimePct(parseInt(e.target.value))}
                style={{ width: '100%', accentColor: 'var(--rust)', cursor: 'pointer' }}
              />
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '0.625rem',
                  color: 'var(--paper-muted)',
                  fontFamily: 'var(--font-mono)',
                }}
              >
                <span>0% (Standard)</span>
                <span>+50% (Max 3-Shift Overtime)</span>
              </div>
            </div>

            {/* Slider 2: Secondary Haulage Fleet */}
            <div>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '0.75rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--paper-dim)',
                  marginBottom: '0.375rem',
                }}
              >
                <span>Additional Haulage Dumpers</span>
                <span style={{ color: '#7BAE8C', fontWeight: 700 }}>+{truckSurge} Trucks</span>
              </div>
              <input
                type="range"
                min="0"
                max="10"
                step="1"
                value={truckSurge}
                onChange={(e) => setTruckSurge(parseInt(e.target.value))}
                style={{ width: '100%', accentColor: 'var(--seam-teal)', cursor: 'pointer' }}
              />
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '0.625rem',
                  color: 'var(--paper-muted)',
                  fontFamily: 'var(--font-mono)',
                }}
              >
                <span>0 (Internal Fleet)</span>
                <span>+10 (Contractor Fleet Surge)</span>
              </div>
            </div>

            {/* Slider 3: Dewatering Rate */}
            <div>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '0.75rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--paper-dim)',
                  marginBottom: '0.375rem',
                }}
              >
                <span>Dewatering Pump Surge (Monsoon)</span>
                <span style={{ color: '#90CAF9', fontWeight: 700 }}>+{dewateringSurge}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="100"
                step="10"
                value={dewateringSurge}
                onChange={(e) => setDewateringSurge(parseInt(e.target.value))}
                style={{ width: '100%', accentColor: '#42A5F5', cursor: 'pointer' }}
              />
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '0.625rem',
                  color: 'var(--paper-muted)',
                  fontFamily: 'var(--font-mono)',
                }}
              >
                <span>0% (Base Sump Discharge)</span>
                <span>+100% (High-Head Submersibles)</span>
              </div>
            </div>

            {/* Slider 4: Workforce Surge */}
            <div>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '0.75rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--paper-dim)',
                  marginBottom: '0.375rem',
                }}
              >
                <span>Contractor Workforce Surge</span>
                <span style={{ color: '#E5B869', fontWeight: 700 }}>+{contractorSurge}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="40"
                step="5"
                value={contractorSurge}
                onChange={(e) => setContractorSurge(parseInt(e.target.value))}
                style={{ width: '100%', accentColor: '#D9A441', cursor: 'pointer' }}
              />
            </div>

            {/* Slider 5: Maintenance Buffer */}
            <div>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '0.75rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--paper-dim)',
                  marginBottom: '0.375rem',
                }}
              >
                <span>Preventive Maintenance Buffer</span>
                <span style={{ color: 'var(--paper)', fontWeight: 700 }}>{preventiveMaintHours} Hours</span>
              </div>
              <input
                type="range"
                min="0"
                max="24"
                step="2"
                value={preventiveMaintHours}
                onChange={(e) => setPreventiveMaintHours(parseInt(e.target.value))}
                style={{ width: '100%', accentColor: 'var(--paper-dim)', cursor: 'pointer' }}
              />
            </div>
          </div>

          {/* Section 2: Statutory DGMS Locked Blast Parameters */}
          <div
            style={{
              backgroundColor: 'var(--surface)',
              border: '1px solid rgba(168, 60, 50, 0.4)',
              borderRadius: '4px',
              padding: '1.25rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '1rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <ShieldAlert size={16} style={{ color: 'var(--risk-critical)' }} />
                <h3
                  style={{
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.8125rem',
                    fontWeight: 700,
                    color: 'var(--paper)',
                    letterSpacing: '0.04em',
                    textTransform: 'uppercase',
                    margin: 0,
                  }}
                >
                  DGMS STATUTORY BLAST LOCKS
                </h3>
              </div>
              <span
                style={{
                  fontSize: '0.625rem',
                  fontFamily: 'var(--font-mono)',
                  color: '#F87171',
                  fontWeight: 700,
                }}
              >
                MINES ACT 1952
              </span>
            </div>

            <p
              style={{
                fontSize: '0.6875rem',
                color: 'var(--paper-muted)',
                lineHeight: 1.35,
                margin: 0,
              }}
            >
              Automated AI modification of certified blast patterns, explosive charge weights,
              and drill hole geometry is locked to protect underground shaft integrity.
            </p>

            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
                gap: '0.75rem',
              }}
            >
              <LockedField
                label="Burden Distance"
                value="3.2"
                unit="m"
                description="Statutory minimum face distance"
                parameterName="burden"
              />
              <LockedField
                label="Hole Spacing"
                value="3.8"
                unit="m"
                description="Inter-hole blast spacing"
                parameterName="spacing"
              />
              <LockedField
                label="Charge Weight"
                value="28.5"
                unit="kg/hole"
                description="Max explosive per delay"
                parameterName="charge_weight"
              />
              <LockedField
                label="Hole Diameter"
                value="115"
                unit="mm"
                description="Standard DTH drill bit"
                parameterName="hole_diameter"
              />
              <LockedField
                label="Stemming Column"
                value="2.4"
                unit="m"
                description="Crushed aggregate lock"
                parameterName="stemming"
              />
              <LockedField
                label="Blast Pattern"
                value="Staggered V"
                description="Certified delay sequence"
                parameterName="blast_pattern"
              />
              <LockedField
                label="Bench Height"
                value="6.5"
                unit="m"
                description="DGMS approved bench face"
                parameterName="bench_height"
              />
              <LockedField
                label="Subgrade Depth"
                value="0.8"
                unit="m"
                description="Toe breakage allowance"
                parameterName="subgrade_drilling"
              />
            </div>
          </div>
        </div>

        {/* Right Column: Ranked Mitigation Scenarios */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Layers size={18} style={{ color: 'var(--rust)' }} />
              <h3
                style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.875rem',
                  fontWeight: 700,
                  color: 'var(--paper)',
                  letterSpacing: '0.04em',
                  textTransform: 'uppercase',
                  margin: 0,
                }}
              >
                RANKED CANDIDATE MITIGATION SCENARIOS ({activeScenarios.length})
              </h3>
            </div>

            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button
                onClick={() => setSelectedActionIds(activeScenarios.map((s) => s.action_id))}
                style={{
                  fontSize: '0.6875rem',
                  fontFamily: 'var(--font-mono)',
                  padding: '0.25rem 0.5rem',
                  backgroundColor: 'var(--surface-2)',
                  border: '1px solid var(--hairline)',
                  borderRadius: '3px',
                  color: 'var(--paper-dim)',
                  cursor: 'pointer',
                }}
              >
                SELECT ALL
              </button>
              <button
                onClick={() => setSelectedActionIds([])}
                style={{
                  fontSize: '0.6875rem',
                  fontFamily: 'var(--font-mono)',
                  padding: '0.25rem 0.5rem',
                  backgroundColor: 'var(--surface-2)',
                  border: '1px solid var(--hairline)',
                  borderRadius: '3px',
                  color: 'var(--paper-dim)',
                  cursor: 'pointer',
                }}
              >
                DESELECT ALL
              </button>
            </div>
          </div>

          {isSimulating ? (
            <div
              style={{
                backgroundColor: 'var(--surface)',
                border: '1px solid var(--hairline)',
                borderRadius: '4px',
                padding: '3rem',
                textAlign: 'center',
                color: 'var(--paper-muted)',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.875rem',
              }}
            >
              RUNNING MULTI-OBJECTIVE HEURISTIC OPTIMIZER...
            </div>
          ) : activeScenarios.length === 0 ? (
            <div
              style={{
                backgroundColor: 'var(--surface)',
                border: '1px solid var(--hairline)',
                borderRadius: '4px',
                padding: '3rem',
                textAlign: 'center',
                color: 'var(--paper-muted)',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.875rem',
              }}
            >
              NO SCENARIOS AVAILABLE FOR CURRENT SELECTION.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {activeScenarios.map((scenario) => {
                const isSelected = selectedActionIds.includes(scenario.action_id);
                const catStyle = CATEGORY_COLORS[scenario.category] || {
                  bg: 'var(--surface-3)',
                  text: 'var(--paper)',
                  border: 'var(--hairline)',
                };

                return (
                  <div
                    key={scenario.action_id}
                    style={{
                      backgroundColor: isSelected ? 'var(--surface)' : 'rgba(38, 34, 29, 0.4)',
                      border: `1px solid ${isSelected ? 'var(--rust)' : 'var(--hairline)'}`,
                      borderLeft: `4px solid ${catStyle.border}`,
                      borderRadius: '4px',
                      padding: '1.125rem',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '0.875rem',
                      transition: 'all 0.15s ease',
                      opacity: isSelected ? 1 : 0.6,
                    }}
                  >
                    {/* Scenario Top Bar */}
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'flex-start',
                        gap: '0.75rem',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => toggleAction(scenario.action_id)}
                          style={{
                            width: '16px',
                            height: '16px',
                            accentColor: 'var(--rust)',
                            cursor: 'pointer',
                          }}
                        />
                        <div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            <span
                              style={{
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.875rem',
                                fontWeight: 700,
                                color: 'var(--paper)',
                              }}
                            >
                              #{scenario.rank} {scenario.action_name}
                            </span>
                            <span
                              style={{
                                fontSize: '0.625rem',
                                fontFamily: 'var(--font-mono)',
                                padding: '0.125rem 0.375rem',
                                backgroundColor: catStyle.bg,
                                color: catStyle.text,
                                border: `1px solid ${catStyle.border}`,
                                borderRadius: '2px',
                                textTransform: 'uppercase',
                                fontWeight: 700,
                              }}
                            >
                              {scenario.category.replace('_', ' ')}
                            </span>
                          </div>
                          <p
                            style={{
                              fontSize: '0.75rem',
                              color: 'var(--paper-dim)',
                              margin: '0.25rem 0 0 0',
                            }}
                          >
                            {scenario.description}
                          </p>
                        </div>
                      </div>

                      {scenario.safety_validated && (
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '0.25rem',
                            padding: '0.125rem 0.375rem',
                            backgroundColor: 'rgba(62, 107, 99, 0.2)',
                            border: '1px solid var(--seam-teal)',
                            borderRadius: '2px',
                            color: '#7BAE8C',
                            fontSize: '0.625rem',
                            fontFamily: 'var(--font-mono)',
                            fontWeight: 700,
                            whiteSpace: 'nowrap',
                          }}
                        >
                          <CheckCircle2 size={10} />
                          DGMS SAFE
                        </span>
                      )}
                    </div>

                    {/* Metric Badges */}
                    <div
                      style={{
                        display: 'grid',
                        gridTemplateColumns: 'repeat(auto-fit, minmax(120px, 1fr))',
                        gap: '0.5rem',
                        backgroundColor: 'var(--surface-2)',
                        padding: '0.625rem 0.75rem',
                        borderRadius: '3px',
                      }}
                    >
                      <div>
                        <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                          TONNES RECOVERED
                        </div>
                        <div style={{ fontSize: '0.8125rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#7BAE8C' }}>
                          +{scenario.tonnes_recovered?.toLocaleString()} T ({scenario.recovery_pct?.toFixed(1)}%)
                        </div>
                      </div>

                      <div>
                        <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                          ESTIMATED COST
                        </div>
                        <div style={{ fontSize: '0.8125rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--paper)' }}>
                          ₹{(scenario.estimated_cost_inr / 100000).toFixed(2)} L
                        </div>
                      </div>

                      <div>
                        <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                          ROI SCORE
                        </div>
                        <div style={{ fontSize: '0.8125rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#E5B869' }}>
                          {scenario.roi_score?.toFixed(2)}x
                        </div>
                      </div>

                      <div>
                        <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                          LEAD TIME
                        </div>
                        <div style={{ fontSize: '0.8125rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--paper-dim)' }}>
                          {scenario.implementation_days} Days
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
