import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useLocation } from 'react-router-dom';
import {
  Sparkles,
  CheckCircle2,
  XCircle,
  Clock,
  ShieldCheck,
  RefreshCw,
  TrendingUp,
  UserCheck,
} from 'lucide-react';
import { recommendationsApi } from '../api/recommendations';
import { StatCard, RiskBadge, Modal } from '../components';
import { useAuth } from '../auth/AuthContext';
import { BackendRecommendationItem, RecommendationStatus } from '../types/recommendations';

const MINES = [
  { id: 'balaghat_demo_scenario', name: 'Balaghat Mine (Crisis Simulation Demo)' },
  { id: 'balaghat_mine', name: 'Balaghat Mine (Operational Normal)' },
  { id: 'dongri_buzurg', name: 'Dongri Buzurg Mine' },
  { id: 'chikla', name: 'Chikla Mine' },
  { id: 'tirodi', name: 'Tirodi Mine' },
  { id: 'mansar', name: 'Mansar Mine' },
  { id: 'gumgaon', name: 'Gumgaon Mine' },
  { id: 'ukwa', name: 'Ukwa Mine' },
  { id: 'bharweli', name: 'Bharweli Mine' },
  { id: 'kandri', name: 'Kandri Mine' },
];

const PRIORITY_BADGES: Record<number, { label: string; color: string; bg: string; border: string }> = {
  1: { label: 'P1 CRITICAL', color: '#F87171', bg: 'rgba(168, 60, 50, 0.2)', border: '#A83C32' },
  2: { label: 'P2 HIGH', color: '#E5B869', bg: 'rgba(217, 164, 65, 0.2)', border: '#D9A441' },
  3: { label: 'P3 MEDIUM', color: '#7BAE8C', bg: 'rgba(62, 107, 99, 0.2)', border: '#3E6B63' },
  4: { label: 'P4 LOW', color: 'var(--paper-dim)', bg: 'var(--surface-3)', border: 'var(--hairline)' },
};

export const Recommendations: React.FC = () => {
  const location = useLocation();
  const { user, hasRole } = useAuth();
  const queryClient = useQueryClient();

  const routeMine = (location.state as any)?.mine_id || 'balaghat';
  const [selectedMine, setSelectedMine] = useState(routeMine);
  const [filterStatus, setFilterStatus] = useState<string>('all');

  // Modal review state
  const [activeItem, setActiveItem] = useState<BackendRecommendationItem | null>(null);
  const [reviewActionType, setReviewActionType] = useState<RecommendationStatus>('approved');
  const [reviewerComment, setReviewerComment] = useState('');
  const [isReviewModalOpen, setIsReviewModalOpen] = useState(false);

  const canReview = hasRole(['admin', 'planner', 'operations_manager']);

  // Fetch recommendations
  const {
    data: recsData,
    isLoading,
    isFetching,
  } = useQuery({
    queryKey: ['recommendations', selectedMine],
    queryFn: () => recommendationsApi.getRecommendations(selectedMine, false),
  });

  // Force regenerate mutation
  const regenerateMutation = useMutation({
    mutationFn: () => recommendationsApi.getRecommendations(selectedMine, true),
    onSuccess: (data) => {
      queryClient.setQueryData(['recommendations', selectedMine], data);
    },
  });

  // Status update mutation
  const updateStatusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: RecommendationStatus }) =>
      recommendationsApi.updateStatus(id, {
        approval_status: status,
        reviewer: user?.name || user?.username || 'Authorized Officer',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['recommendations', selectedMine] });
      setIsReviewModalOpen(false);
      setActiveItem(null);
      setReviewerComment('');
    },
  });

  const handleOpenReview = (item: BackendRecommendationItem, actionType: RecommendationStatus) => {
    setActiveItem(item);
    setReviewActionType(actionType);
    setIsReviewModalOpen(true);
  };

  const handleConfirmReview = (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeItem) return;
    updateStatusMutation.mutate({
      id: activeItem.id,
      status: reviewActionType,
    });
  };

  const allRecs = recsData?.recommendations || [];

  const filteredRecs = allRecs.filter((r) => {
    if (filterStatus === 'all') return true;
    return r.approval_status === filterStatus;
  });

  // Metrics
  const approvedItems = allRecs.filter((r) => r.approval_status === 'approved');
  const approvedTonnage = approvedItems.reduce((acc, r) => acc + (r.predicted_recovery_tonnes || 0), 0);
  const pendingCount = allRecs.filter((r) => r.approval_status === 'pending').length;
  const approvedCount = approvedItems.length;

  return (
    <div style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Top Header */}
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
              ACTIVE MINING FACILITY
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
              CURRENT RISK TIER
            </div>
            <RiskBadge tier={recsData?.risk_tier || 'low'} />
          </div>
        </div>

        <button
          onClick={() => regenerateMutation.mutate()}
          disabled={isFetching || regenerateMutation.isPending}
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
            cursor: isFetching || regenerateMutation.isPending ? 'wait' : 'pointer',
          }}
        >
          <RefreshCw
            size={14}
            style={{
              animation:
                isFetching || regenerateMutation.isPending ? 'spin 1s linear infinite' : 'none',
              color: 'var(--rust)',
            }}
          />
          <span>RE-EVALUATE RECOMMENDATIONS</span>
        </button>
      </div>

      {/* Stat Cards Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: '1rem',
        }}
      >
        <StatCard
          title="APPROVED RECOVERY TONNAGE"
          value={approvedTonnage.toLocaleString()}
          unit="Tonnes"
          subtitle="Signed off for shift deployment"
          statusColor="#5C8A6B"
          icon={TrendingUp}
        />

        <StatCard
          title="ACTION APPROVAL RATIO"
          value={allRecs.length > 0 ? `${Math.round((approvedCount / allRecs.length) * 100)}%` : '0%'}
          subtitle={`${approvedCount} of ${allRecs.length} actions validated`}
          statusColor="var(--rust)"
          icon={ShieldCheck}
        />

        <StatCard
          title="PENDING HUMAN-IN-THE-LOOP"
          value={pendingCount}
          unit="Actions"
          subtitle="Awaiting Planner/Manager signature"
          statusColor={pendingCount > 0 ? 'var(--risk-high)' : '#5C8A6B'}
          icon={Clock}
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
              GOVERNANCE PROTOCOL
            </span>
            <UserCheck size={16} style={{ color: '#5C8A6B' }} />
          </div>

          <div style={{ fontSize: '0.8125rem', color: 'var(--paper)', fontWeight: 600, fontFamily: 'var(--font-mono)' }}>
            {canReview ? 'FULL APPROVAL AUTHORITY' : 'READ-ONLY AUDIT ACCESS'}
          </div>

          <div style={{ fontSize: '0.6875rem', color: 'var(--paper-muted)', fontFamily: 'var(--font-mono)' }}>
            Logged by: {user?.role.toUpperCase()}
          </div>
        </div>
      </div>

      {/* Filter Tabs & Action Cards List */}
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
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '1rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Sparkles size={18} style={{ color: 'var(--rust)' }} />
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
              PRESCRIPTIVE OPERATIONAL DISPATCH LEDGER ({filteredRecs.length})
            </h3>
          </div>

          {/* Filter Pills */}
          <div style={{ display: 'flex', gap: '0.375rem' }}>
            {[
              { id: 'all', label: `ALL (${allRecs.length})` },
              { id: 'pending', label: `PENDING (${pendingCount})` },
              { id: 'approved', label: `APPROVED (${approvedCount})` },
              { id: 'rejected', label: `REJECTED (${allRecs.filter((r) => r.approval_status === 'rejected').length})` },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setFilterStatus(tab.id)}
                style={{
                  padding: '0.375rem 0.75rem',
                  borderRadius: '3px',
                  border: '1px solid',
                  borderColor: filterStatus === tab.id ? 'var(--rust)' : 'var(--hairline)',
                  backgroundColor: filterStatus === tab.id ? 'var(--surface-3)' : 'var(--surface-2)',
                  color: filterStatus === tab.id ? 'var(--paper)' : 'var(--paper-dim)',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.6875rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                }}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {/* Content */}
        {isLoading ? (
          <div
            style={{
              padding: '3rem',
              textAlign: 'center',
              color: 'var(--paper-muted)',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.875rem',
            }}
          >
            FETCHING ACTION RECOMMENDATION LEDGER...
          </div>
        ) : filteredRecs.length === 0 ? (
          <div
            style={{
              padding: '3rem',
              textAlign: 'center',
              color: 'var(--paper-muted)',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.875rem',
            }}
          >
            NO RECOMMENDATIONS MATCHING STATUS "{filterStatus.toUpperCase()}".
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {filteredRecs.map((item) => {
              const priority = PRIORITY_BADGES[item.priority] || PRIORITY_BADGES[3];

              return (
                <div
                  key={item.id}
                  style={{
                    backgroundColor: 'var(--surface-2)',
                    border: '1px solid var(--hairline)',
                    borderLeft: `4px solid ${
                      item.approval_status === 'approved'
                        ? '#5C8A6B'
                        : item.approval_status === 'rejected'
                        ? '#A83C32'
                        : priority.border
                    }`,
                    borderRadius: '4px',
                    padding: '1.25rem',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '1rem',
                  }}
                >
                  {/* Top line: Priority, Scenario ID, Status */}
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'flex-start',
                      flexWrap: 'wrap',
                      gap: '0.75rem',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', flexWrap: 'wrap' }}>
                      <span
                        style={{
                          fontSize: '0.625rem',
                          fontFamily: 'var(--font-mono)',
                          padding: '0.125rem 0.5rem',
                          backgroundColor: priority.bg,
                          color: priority.color,
                          border: `1px solid ${priority.border}`,
                          borderRadius: '2px',
                          fontWeight: 700,
                        }}
                      >
                        {priority.label}
                      </span>

                      <span
                        style={{
                          fontFamily: 'var(--font-mono)',
                          fontSize: '0.75rem',
                          color: 'var(--paper-muted)',
                        }}
                      >
                        REF: {item.scenario_id}
                      </span>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      {item.approval_status === 'approved' && (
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
                          APPROVED
                        </span>
                      )}

                      {item.approval_status === 'rejected' && (
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '0.25rem',
                            padding: '0.125rem 0.5rem',
                            backgroundColor: 'rgba(168, 60, 50, 0.25)',
                            border: '1px solid var(--risk-critical)',
                            borderRadius: '2px',
                            color: '#F87171',
                            fontSize: '0.6875rem',
                            fontFamily: 'var(--font-mono)',
                            fontWeight: 700,
                          }}
                        >
                          <XCircle size={12} />
                          REJECTED
                        </span>
                      )}

                      {item.approval_status === 'pending' && (
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '0.25rem',
                            padding: '0.125rem 0.5rem',
                            backgroundColor: 'rgba(217, 164, 65, 0.2)',
                            border: '1px solid var(--risk-high)',
                            borderRadius: '2px',
                            color: '#E5B869',
                            fontSize: '0.6875rem',
                            fontFamily: 'var(--font-mono)',
                            fontWeight: 700,
                          }}
                        >
                          <Clock size={12} />
                          PENDING REVIEW
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Action Description */}
                  <div>
                    <h4
                      style={{
                        margin: '0 0 0.375rem 0',
                        fontSize: '0.9375rem',
                        fontWeight: 600,
                        color: 'var(--paper)',
                        fontFamily: 'var(--font-sans)',
                      }}
                    >
                      {item.action_text}
                    </h4>
                    {item.reviewed_by && (
                      <div
                        style={{
                          fontSize: '0.6875rem',
                          fontFamily: 'var(--font-mono)',
                          color: 'var(--paper-muted)',
                          marginTop: '0.375rem',
                        }}
                      >
                        Audited by: {item.reviewed_by}{' '}
                        {item.reviewed_at && `on ${new Date(item.reviewed_at).toLocaleDateString()}`}
                      </div>
                    )}
                  </div>

                  {/* Metric Ribbon & Action Buttons */}
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      flexWrap: 'wrap',
                      gap: '1rem',
                      paddingTop: '0.75rem',
                      borderTop: '1px solid var(--hairline)',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '1.5rem', flexWrap: 'wrap' }}>
                      <div>
                        <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                          PREDICTED RECOVERY
                        </div>
                        <div style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#7BAE8C' }}>
                          +{item.predicted_recovery_tonnes?.toLocaleString()} Tonnes
                        </div>
                      </div>

                      {item.estimated_cost_inr !== undefined && (
                        <div>
                          <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                            ESTIMATED COST
                          </div>
                          <div style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--paper)' }}>
                            ₹{(item.estimated_cost_inr / 100000).toFixed(2)} Lakhs
                          </div>
                        </div>
                      )}

                      {item.roi_score !== undefined && (
                        <div>
                          <div style={{ fontSize: '0.625rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                            ROI MULTIPLIER
                          </div>
                          <div style={{ fontSize: '0.875rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#E5B869' }}>
                            {item.roi_score.toFixed(2)}x
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Human in the loop action buttons */}
                    {canReview && (
                      <div style={{ display: 'flex', gap: '0.5rem' }}>
                        {item.approval_status !== 'approved' && (
                          <button
                            onClick={() => handleOpenReview(item, 'approved')}
                            style={{
                              display: 'flex',
                              alignItems: 'center',
                              gap: '0.375rem',
                              padding: '0.375rem 0.75rem',
                              backgroundColor: 'rgba(62, 107, 99, 0.25)',
                              border: '1px solid var(--seam-teal)',
                              borderRadius: '3px',
                              color: '#7BAE8C',
                              fontFamily: 'var(--font-mono)',
                              fontSize: '0.6875rem',
                              fontWeight: 700,
                              cursor: 'pointer',
                            }}
                          >
                            <CheckCircle2 size={12} />
                            APPROVE ACTION
                          </button>
                        )}

                        {item.approval_status !== 'rejected' && (
                          <button
                            onClick={() => handleOpenReview(item, 'rejected')}
                            style={{
                              display: 'flex',
                              alignItems: 'center',
                              gap: '0.375rem',
                              padding: '0.375rem 0.75rem',
                              backgroundColor: 'rgba(168, 60, 50, 0.2)',
                              border: '1px solid var(--risk-critical)',
                              borderRadius: '3px',
                              color: '#F87171',
                              fontFamily: 'var(--font-mono)',
                              fontSize: '0.6875rem',
                              fontWeight: 700,
                              cursor: 'pointer',
                            }}
                          >
                            <XCircle size={12} />
                            REJECT
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Statutory Sign-off Modal */}
      <Modal
        isOpen={isReviewModalOpen}
        onClose={() => setIsReviewModalOpen(false)}
        title={reviewActionType === 'approved' ? 'STATUTORY SHIFT APPROVAL' : 'REJECT MITIGATION ACTION'}
      >
        {activeItem && (
          <form onSubmit={handleConfirmReview} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div
              style={{
                padding: '0.75rem',
                backgroundColor: 'var(--surface)',
                border: '1px solid var(--hairline)',
                borderRadius: '4px',
              }}
            >
              <div style={{ fontSize: '0.6875rem', fontFamily: 'var(--font-mono)', color: 'var(--paper-muted)' }}>
                PROPOSED INTERVENTION:
              </div>
              <div style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--paper)', marginTop: '0.25rem' }}>
                {activeItem.action_text}
              </div>
              <div
                style={{
                  fontSize: '0.75rem',
                  fontFamily: 'var(--font-mono)',
                  color: '#7BAE8C',
                  marginTop: '0.375rem',
                }}
              >
                Predicted Recovery: +{activeItem.predicted_recovery_tonnes?.toLocaleString()} Tonnes
              </div>
            </div>

            <div>
              <label
                style={{
                  display: 'block',
                  fontSize: '0.75rem',
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--paper-dim)',
                  marginBottom: '0.375rem',
                  textTransform: 'uppercase',
                }}
              >
                Officer Audit / Shift Notes
              </label>
              <textarea
                rows={3}
                value={reviewerComment}
                onChange={(e) => setReviewerComment(e.target.value)}
                placeholder="Enter statutory verification rationale, shift allocation, or rejection grounds..."
                style={{
                  width: '100%',
                  padding: '0.625rem',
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

            <div
              style={{
                fontSize: '0.6875rem',
                color: 'var(--paper-muted)',
                lineHeight: 1.35,
              }}
            >
              🔒 Signing off as <strong>{user?.name || user?.username}</strong> ({user?.role.toUpperCase()}).
              This transaction is recorded in the statutory compliance audit register.
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.5rem' }}>
              <button
                type="button"
                onClick={() => setIsReviewModalOpen(false)}
                style={{
                  padding: '0.5rem 1rem',
                  backgroundColor: 'var(--surface)',
                  border: '1px solid var(--hairline)',
                  borderRadius: '4px',
                  color: 'var(--paper-dim)',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.75rem',
                  cursor: 'pointer',
                }}
              >
                CANCEL
              </button>

              <button
                type="submit"
                disabled={updateStatusMutation.isPending}
                style={{
                  padding: '0.5rem 1.125rem',
                  backgroundColor: reviewActionType === 'approved' ? 'var(--seam-teal)' : 'var(--risk-critical)',
                  border: 'none',
                  borderRadius: '4px',
                  color: 'var(--paper)',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                  cursor: updateStatusMutation.isPending ? 'wait' : 'pointer',
                }}
              >
                {updateStatusMutation.isPending
                  ? 'RECORDING SIGN-OFF...'
                  : reviewActionType === 'approved'
                  ? 'CONFIRM STATUTORY APPROVAL'
                  : 'CONFIRM ACTION REJECTION'}
              </button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
