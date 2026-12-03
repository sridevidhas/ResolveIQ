import { Link, useNavigate } from 'react-router-dom';
import { AlertOctagon, Clock, Flame, UserCheck, Users } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useFetch } from '../../hooks/useFetch';
import { getBriefing, getDashboard, getEscalations, getReports, getRiskRadar } from '../../api/analyticsApi';
import { listCustomers } from '../../api/customerApi';
import { Async, Card, EmptyState, PageHeader, SkeletonRows, StatCard } from '../../components/common/ui';
import { PriorityBadge } from '../../components/common/Badges';
import BriefingPanel from '../../components/cards/BriefingPanel';
import { BarList, Donut, LineChart } from '../../components/charts/Charts';
import { PRIORITIES, PRIORITY_COLORS, STATUSES, STATUS_COLORS } from '../../utils/constants';

function AttentionList({ title, icon: Icon, tone, items, viewAll, empty }) {
  const colors = { coral: ['var(--coral-soft)', '#b91c1c'], amber: ['var(--amber-soft)', '#92400e'], violet: ['var(--violet-soft)', '#5b21b6'], teal: ['var(--teal-soft)', 'var(--teal-dark)'] }[tone];
  return (
    <div>
      <div className="row spread" style={{ padding: '12px 18px 6px' }}>
        <div className="row"><span className="attention-ico" style={{ background: colors[0], color: colors[1], width: 28, height: 28 }}><Icon size={15} /></span><strong>{title}</strong></div>
        {viewAll && <Link to={viewAll} style={{ fontSize: 12.5 }}>View all</Link>}
      </div>
      {items.length === 0 && <p className="muted" style={{ padding: '2px 18px 14px 56px' }}>{empty}</p>}
      {items.map((it) => (
        <Link key={it.key} to={it.to} className="attention-item" style={{ color: 'inherit', textDecoration: 'none' }}>
          <div className="grow" style={{ paddingLeft: 38 }}>
            <div><span className="mono muted">{it.code}</span> <span className="cell-title">{it.primary}</span></div>
            <div className="muted" style={{ fontSize: 12.5 }}>{it.secondary}</div>
          </div>
          {it.priority && <PriorityBadge priority={it.priority} />}
        </Link>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const { user, isManager } = useAuth();
  const navigate = useNavigate();
  const dashboard = useFetch(getDashboard);
  const briefing = useFetch(getBriefing);
  const radar = useFetch(getRiskRadar);
  const reports = useFetch(() => getReports(14));
  const repeat = useFetch(() => listCustomers({ ordering: '-open_tickets' }));
  const escalations = useFetch(getEscalations, [], { enabled: isManager });

  const d = dashboard.data;
  const go = (qs) => () => navigate(`/tickets${qs}`);
  const toItems = (tickets, secondary) => (tickets || []).slice(0, 4).map((t) => ({
    key: t.id, to: `/tickets/${t.id}`, code: t.request_code, primary: t.subject,
    secondary: secondary(t), priority: t.priority,
  }));

  const repeated = (repeat.data?.results || []).filter((c) => c.open_tickets >= 2).slice(0, 4);

  return (
    <>
      <PageHeader title={`Good ${new Date().getHours() < 12 ? 'morning' : new Date().getHours() < 18 ? 'afternoon' : 'evening'}, ${user.name.split(' ')[0]}`}
        subtitle={isManager ? 'Operations overview across the whole support team.' : 'Your assigned requests at a glance.'} />

      <div className="grid cols-6 keep2" style={{ marginBottom: 16 }}>
        <StatCard label="Total tickets" value={d?.total} tone="violet" loading={dashboard.loading && !d} onClick={go('')} />
        <StatCard label="Open" value={d?.open} tone="teal" loading={dashboard.loading && !d} onClick={go('?open=true')} />
        <StatCard label="Critical (open)" value={d?.critical} tone="coral" loading={dashboard.loading && !d} onClick={go('?priority=critical&open=true')} />
        <StatCard label="SLA breached" value={d?.sla_breached} tone="coral" loading={dashboard.loading && !d} onClick={go('?sla=breached')} />
        <StatCard label="Approaching SLA" value={d?.sla_at_risk} tone="amber" loading={dashboard.loading && !d} onClick={go('?sla=at_risk')} />
        <StatCard label="Resolved" value={d?.resolved} tone="green" loading={dashboard.loading && !d} onClick={go('?status=resolved')} />
      </div>
      {dashboard.error && <div className="callout coral" role="alert" style={{ marginBottom: 16 }}>Could not load statistics: {dashboard.error} <button className="link-btn" onClick={dashboard.reload}>Retry</button></div>}

      <div className="grid two-one">
        <Card title="What needs attention today?" flush
          actions={<Link to="/sla" className="btn secondary sm">SLA Risk Radar</Link>}>
          <Async state={radar} skeleton={<SkeletonRows rows={6} />}>
            {(r) => (
              <div className="grid cols-2" style={{ gap: 0 }}>
                <AttentionList title="Critical, unresolved" icon={Flame} tone="coral" viewAll="/tickets?priority=critical&open=true"
                  items={toItems(r.critical.tickets, (t) => `${t.customer_id} · ${t.sla.label}`)} empty="No critical requests are open." />
                <AttentionList title="Approaching SLA deadline" icon={Clock} tone="amber" viewAll="/tickets?sla=at_risk"
                  items={toItems(r.at_risk.tickets, (t) => `${t.customer_id} · ${t.sla.label}`)} empty="Nothing is close to its deadline." />
                <AttentionList title="Overdue" icon={AlertOctagon} tone="coral" viewAll="/tickets?sla=breached"
                  items={toItems(r.breached.tickets, (t) => `${t.customer_id} · ${t.sla.label}`)} empty="No requests are overdue." />
                {isManager ? (
                  <AttentionList title="Needs manager intervention" icon={UserCheck} tone="violet" viewAll="/intelligence"
                    items={(escalations.data || []).filter((e) => e.level === 'urgent').slice(0, 4).map((e) => ({
                      key: e.ticket.id, to: `/tickets/${e.ticket.id}`, code: e.ticket.request_code, primary: e.ticket.subject,
                      secondary: e.reasons[0], priority: e.ticket.priority }))}
                    empty={escalations.loading ? 'Loading...' : 'No urgent escalations.'} />
                ) : (
                  <AttentionList title="Waiting for the longest" icon={UserCheck} tone="violet" viewAll="/tickets?open=true"
                    items={toItems(r.long_waiting.tickets, (t) => `${t.customer_id} · created ${new Date(t.created_at).toLocaleDateString()}`)} empty="Nothing has been waiting long." />
                )}
                <div style={{ gridColumn: '1 / -1', borderTop: '1px solid var(--border)' }}>
                  <AttentionList title="Customers with repeated complaints" icon={Users} tone="teal" viewAll="/customers"
                    items={repeated.map((c) => ({ key: c.id, to: `/customers/${c.id}`, code: c.customer_id, primary: c.name,
                      secondary: `${c.open_tickets} unresolved requests · ${c.company || 'no company'}` }))}
                    empty={repeat.loading ? 'Loading...' : 'No customer has more than one unresolved request.'} />
                </div>
              </div>
            )}
          </Async>
        </Card>
        <BriefingPanel state={briefing} ticketLinks />
      </div>

      <div className="grid cols-3 mt">
        <Card title="Ticket status">
          <Async state={dashboard} skeleton={<SkeletonRows rows={3} />}>
            {(x) => <Donut centerLabel="tickets" segments={STATUSES.map((s) => ({ label: s.label, value: x.by_status[s.value] || 0, color: STATUS_COLORS[s.value] }))} />}
          </Async>
        </Card>
        <Card title="Open tickets by priority">
          <Async state={dashboard} skeleton={<SkeletonRows rows={3} />}>
            {(x) => <BarList items={PRIORITIES.map((p) => ({ label: p.label, value: x.by_priority[p.value] || 0, color: PRIORITY_COLORS[p.value] }))} />}
          </Async>
        </Card>
        <Card title="SLA compliance (finished tickets)">
          <Async state={reports} skeleton={<SkeletonRows rows={3} />}>
            {(r) => r.sla_compliance.finished_with_sla === 0
              ? <EmptyState title="Not enough data" message="No finished tickets with an SLA yet." />
              : <>
                <Donut centerValue={`${r.sla_compliance.percent}%`} centerLabel="met SLA"
                  segments={[{ label: 'Resolved within SLA', value: r.sla_compliance.met, color: '#16a34a' },
                    { label: 'Resolved after deadline', value: r.sla_compliance.finished_with_sla - r.sla_compliance.met, color: '#dc2626' }]} />
                <p className="muted" style={{ marginTop: 8 }}>{r.sla_compliance.open_breached_now} open request(s) are currently overdue.</p>
              </>}
          </Async>
        </Card>
      </div>

      <div className="grid cols-2 mt">
        <Card title="Tickets created vs resolved (last 14 days)">
          <Async state={reports} skeleton={<SkeletonRows rows={4} />}>
            {(r) => <LineChart data={r.series} series={[{ key: 'created', label: 'Created', color: '#2563eb' }, { key: 'resolved', label: 'Resolved', color: '#16a34a' }]} />}
          </Async>
        </Card>
        <Card title={isManager ? 'Agent workload (pending requests)' : 'Your workload'}>
          <Async state={dashboard} skeleton={<SkeletonRows rows={4} />}>
            {(x) => <BarList emptyText="No agents yet." items={x.workload.map((w) => ({ label: w.name, value: w.pending, color: w.overdue ? '#dc2626' : '#2563eb' }))} />}
          </Async>
          <p className="muted" style={{ marginTop: 6 }}>Red bars: the agent has overdue requests.</p>
        </Card>
      </div>
    </>
  );
}
