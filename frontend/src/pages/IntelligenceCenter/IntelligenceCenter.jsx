import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Lightbulb } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useFetch } from '../../hooks/useFetch';
import { getBriefing, getEscalations, getRecurringIssues, getRiskRadar } from '../../api/analyticsApi';
import { Async, Button, Card, EmptyState, PageHeader, SkeletonRows, StatCard } from '../../components/common/ui';
import { PriorityBadge } from '../../components/common/Badges';
import BriefingPanel from '../../components/cards/BriefingPanel';
import AssignModal from '../../components/modals/AssignModal';
import { BarList } from '../../components/charts/Charts';
import { CATEGORY_COLORS } from '../../utils/constants';

function NextBestActions({ isManager, radar }) {
  const escalations = useFetch(getEscalations, [], { enabled: isManager });
  const [assigning, setAssigning] = useState(null);

  if (!isManager) {
    // Agents cannot see manager escalations; show their own most urgent requests instead.
    const own = radar.data ? [...radar.data.breached.tickets, ...radar.data.critical.tickets].filter((t, i, a) => a.findIndex((x) => x.id === t.id) === i).slice(0, 5) : [];
    return (
      <Async state={radar} skeleton={<SkeletonRows rows={3} />}>
        {() => own.length === 0 ? <EmptyState title="No urgent actions" message="None of your requests are critical or overdue." />
          : <div className="stack" style={{ gap: 0 }}>{own.map((t) => (
            <Link key={t.id} to={`/tickets/${t.id}`} className="attention-item" style={{ color: 'inherit', textDecoration: 'none' }}>
              <div className="grow"><span className="mono muted">{t.request_code}</span> <span className="cell-title">{t.subject}</span>
                <div className="muted" style={{ fontSize: 12.5 }}>Update the customer or resolve it. {t.sla.label}</div></div>
              <PriorityBadge priority={t.priority} />
            </Link>))}</div>}
      </Async>
    );
  }
  return (
    <Async state={escalations} skeleton={<SkeletonRows rows={4} />}>
      {(rows) => rows.length === 0 ? <EmptyState title="No escalations needed" message="No request currently matches an escalation rule." />
        : <>
          <div className="stack" style={{ gap: 0 }}>
            {rows.slice(0, 6).map((r) => (
              <div key={r.ticket.id} className="attention-item" style={{ alignItems: 'flex-start' }}>
                <div className="grow">
                  <div className="row wrap"><span className="mono muted">{r.ticket.request_code}</span><Link to={`/tickets/${r.ticket.id}`} className="cell-title">{r.ticket.subject}</Link>
                    <PriorityBadge priority={r.ticket.priority} />
                    <span className={`badge ${r.level === 'urgent' ? 'b-critical' : 'b-medium'}`}>{r.level === 'urgent' ? 'Urgent' : 'Watch'}</span></div>
                  <ul className="reasons" style={{ margin: '6px 0 8px' }}>{r.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
                  <div className="row wrap">
                    <Link to={`/tickets/${r.ticket.id}`} className="btn secondary sm">Review & escalate</Link>
                    {!r.ticket.assigned_to && <Button size="sm" variant="primary" onClick={() => setAssigning(r.ticket)}>Suggest agent...</Button>}
                  </div>
                </div>
              </div>
            ))}
          </div>
          <p className="hint" style={{ padding: '10px 18px' }}>Flags come from fixed SLA rules. Nothing is changed until you confirm in the ticket or the assignment dialog.</p>
          {assigning && <AssignModal ticket={assigning} onClose={() => setAssigning(null)} onDone={() => { setAssigning(null); escalations.reload(); radar.reload(); }} />}
        </>}
    </Async>
  );
}

export default function IntelligenceCenter() {
  const { isManager } = useAuth();
  const briefing = useFetch(getBriefing);
  const recurring = useFetch(getRecurringIssues);
  const radar = useFetch(getRiskRadar);
  const r = radar.data;

  return (
    <>
      <PageHeader title="Intelligence Center" subtitle="The situation across your support operation, and what to do about it." />
      <div className="grid two-one">
        <div className="stack">
          <Card title="SLA risk overview" actions={<Link to="/sla" className="btn secondary sm">Open Risk Radar</Link>}>
            <div className="grid cols-4 keep2">
              <StatCard label="Critical (open)" value={r?.critical.count} tone="coral" loading={radar.loading && !r} />
              <StatCard label="SLA breached" value={r?.breached.count} tone="coral" loading={radar.loading && !r} />
              <StatCard label="Approaching SLA" value={r?.at_risk.count} tone="amber" loading={radar.loading && !r} />
              <StatCard label="Unassigned" value={r?.unassigned.count} tone="violet" loading={radar.loading && !r} />
            </div>
            {radar.error && <p className="error-text" role="alert" style={{ marginTop: 8 }}>{radar.error}</p>}
          </Card>

          <Card title="Recurring issue intelligence" actions={<Link to="/recurring" className="btn secondary sm">All issues</Link>}>
            <Async state={recurring} skeleton={<SkeletonRows rows={3} />}>
              {(groups) => groups.length === 0
                ? <EmptyState title="No recurring issues" message="No group of similar unresolved complaints across customers was found." />
                : <div className="stack">{groups.map((g) => (
                  <div key={g.category} className="callout violet">
                    <div className="row spread wrap"><strong>{g.category_label}</strong><span>{g.count} complaints · {g.customer_count} customers</span></div>
                    <div className="row wrap" style={{ gap: 6, marginTop: 6 }}>{g.request_codes.slice(0, 8).map((c) => <span key={c} className="badge b-low mono">{c}</span>)}</div>
                    <div style={{ marginTop: 6 }}>{g.suggestion}</div>
                  </div>))}</div>}
            </Async>
          </Card>

          <Card title="Customer impact">
            <Async state={recurring} skeleton={<SkeletonRows rows={3} />}>
              {(groups) => {
                const unique = new Set(groups.flatMap((g) => g.tickets.map((t) => t.customer_id)));
                return groups.length === 0 ? <p className="muted">No recurring issue is currently affecting multiple customers.</p> : <>
                  <p style={{ marginBottom: 12 }}><strong style={{ fontSize: 22 }}>{unique.size}</strong> <span className="muted">distinct customers have an unresolved request that belongs to a possible recurring issue.</span></p>
                  <div className="muted" style={{ fontWeight: 600, marginBottom: 6 }}>Customers affected</div>
                  <BarList items={groups.map((g, i) => ({ label: g.category_label, value: g.customer_count, color: CATEGORY_COLORS[i % CATEGORY_COLORS.length] }))} />
                  <div className="muted" style={{ fontWeight: 600, margin: '12px 0 6px' }}>Requests involved</div>
                  <BarList items={groups.map((g, i) => ({ label: g.category_label, value: g.count, color: CATEGORY_COLORS[i % CATEGORY_COLORS.length] }))} />
                </>;
              }}
            </Async>
          </Card>
        </div>

        <div className="stack">
          <BriefingPanel state={briefing} ticketLinks />
          <Card title="Smart next best actions" actions={<Lightbulb size={16} color="#7c3aed" />} flush>
            <NextBestActions isManager={isManager} radar={radar} />
          </Card>
        </div>
      </div>
    </>
  );
}
