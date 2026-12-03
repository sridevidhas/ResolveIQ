import { useState } from 'react';
import { useFetch } from '../../hooks/useFetch';
import { getReports } from '../../api/analyticsApi';
import { Async, Card, EmptyState, PageHeader, SkeletonRows, StatCard } from '../../components/common/ui';
import { BarList, Donut, LineChart } from '../../components/charts/Charts';
import { CATEGORIES, CATEGORY_COLORS, PRIORITIES, PRIORITY_COLORS } from '../../utils/constants';

export default function Reports() {
  const [days, setDays] = useState(30);
  const state = useFetch(() => getReports(days), [days]);
  const r = state.data;
  const created = r?.series.reduce((s, d) => s + d.created, 0);
  const resolved = r?.series.reduce((s, d) => s + d.resolved, 0);

  return (
    <>
      <PageHeader title="Reports & Analytics" subtitle="Calculated from your ticket records for the records you are allowed to see."
        actions={<select className="input" style={{ width: 'auto' }} aria-label="Report period" value={days} onChange={(e) => setDays(Number(e.target.value))}>
          <option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option>
        </select>} />
      <div className="grid cols-4 keep2" style={{ marginBottom: 16 }}>
        <StatCard label={`Created (${days}d)`} value={created} tone="teal" loading={state.loading && !r} />
        <StatCard label={`Resolved (${days}d)`} value={resolved} tone="green" loading={state.loading && !r} />
        <StatCard label="Avg resolution time" tone="violet" loading={state.loading && !r}
          value={r ? (r.avg_resolution_hours === null ? 'n/a' : `${r.avg_resolution_hours}h`) : undefined}
          sub={r ? (r.avg_resolution_hours === null ? 'No resolved tickets with timestamps' : `across ${r.resolved_count} resolved tickets (all time)`) : undefined} />
        <StatCard label="SLA compliance" tone="amber" loading={state.loading && !r}
          value={r ? (r.sla_compliance.percent === null ? 'n/a' : `${r.sla_compliance.percent}%`) : undefined}
          sub={r ? (r.sla_compliance.percent === null ? 'No finished tickets yet' : `${r.sla_compliance.met} of ${r.sla_compliance.finished_with_sla} resolved within SLA`) : undefined} />
      </div>
      {state.error && !r && <div className="callout coral" role="alert">Could not load reports: {state.error} <button className="link-btn" onClick={state.reload}>Retry</button></div>}

      <div className="grid cols-2">
        <Card title="Tickets created vs resolved">
          <Async state={state} skeleton={<SkeletonRows rows={4} />}>
            {(x) => <LineChart data={x.series} series={[{ key: 'created', label: 'Created', color: '#2563eb' }, { key: 'resolved', label: 'Resolved', color: '#16a34a' }]} />}
          </Async>
        </Card>
        <Card title="SLA right now">
          <Async state={state} skeleton={<SkeletonRows rows={3} />}>
            {(x) => <Donut centerValue={x.sla_compliance.open_total - x.sla_compliance.open_breached_now} centerLabel="open, in SLA"
              segments={[{ label: 'Open within SLA', value: x.sla_compliance.open_total - x.sla_compliance.open_breached_now, color: '#16a34a' },
                { label: 'Open and overdue', value: x.sla_compliance.open_breached_now, color: '#dc2626' }]} />}
          </Async>
        </Card>
        <Card title="Priority distribution (all tickets)">
          <Async state={state} skeleton={<SkeletonRows rows={3} />}>
            {(x) => <BarList items={PRIORITIES.map((p) => ({ label: p.label, value: x.by_priority[p.value] || 0, color: PRIORITY_COLORS[p.value] }))} />}
          </Async>
        </Card>
        <Card title="Category distribution (all tickets)">
          <Async state={state} skeleton={<SkeletonRows rows={3} />}>
            {(x) => <Donut centerLabel="tickets" segments={CATEGORIES.map((c, i) => ({ label: c.label, value: x.by_category[c.value] || 0, color: CATEGORY_COLORS[i] })).filter((s) => s.value > 0)} />}
          </Async>
        </Card>
        <Card title="Agent workload (pending)">
          <Async state={state} skeleton={<SkeletonRows rows={3} />}>
            {(x) => <BarList emptyText="No agents." items={x.workload.map((w) => ({ label: w.name, value: w.pending, color: w.overdue ? '#dc2626' : '#2563eb' }))} />}
          </Async>
        </Card>
        <Card title="Recurring complaint trend">
          <EmptyState title="Not available" message="A trend needs a stored history of past detections, which this prototype does not keep. Current recurring issues are on the Issue Intelligence page." />
        </Card>
      </div>
    </>
  );
}
