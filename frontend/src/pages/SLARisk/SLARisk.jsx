import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { useFetch } from '../../hooks/useFetch';
import { listTickets } from '../../api/ticketApi';
import { Button, Card, EmptyState, ErrorState, PageHeader, SkeletonRows } from '../../components/common/ui';
import Pagination from '../../components/tables/Pagination';
import TicketTable from '../../components/tables/TicketTable';
import { PRIORITIES } from '../../utils/constants';
import { timeAgo } from '../../utils/format';

// Each tab is a plain filtered query of the ticket API, so every number and countdown
// comes from the server's SLA rules at the moment of loading (nothing is computed from
// stale browser data). Use Refresh to re-read.
const TABS = [
  { key: 'critical', label: 'Critical / breached', params: { sla: 'critical_or_breached' }, tone: 'var(--coral)', help: 'Open requests that are critical priority or already past their SLA deadline.' },
  { key: 'at_risk', label: 'At risk', params: { sla: 'at_risk' }, tone: 'var(--amber)', help: 'Open requests due within the next 4 hours.' },
  { key: 'on_track', label: 'Within SLA', params: { sla: 'on_track' }, tone: 'var(--green)', help: 'Open requests with more than 4 hours left.' },
  { key: 'waiting', label: 'Waiting for customer', params: { status: 'waiting_customer' }, tone: 'var(--violet)', help: 'Waiting for the customer to reply. (The SLA clock keeps running in this prototype.)' },
  { key: 'resolved', label: 'Resolved', params: { status: 'resolved' }, tone: 'var(--teal)', help: 'Resolved requests.' },
];

export default function SLARisk() {
  const [tab, setTab] = useState('critical');
  const [priority, setPriority] = useState('');
  const [page, setPage] = useState(1);
  const [counts, setCounts] = useState({});
  const [loadedAt, setLoadedAt] = useState(new Date().toISOString());
  const current = TABS.find((t) => t.key === tab);

  const loadCounts = () => Promise.all(TABS.map((t) => listTickets({ ...t.params, page: 1 }).then((d) => [t.key, d.count]).catch(() => [t.key, null])))
    .then((rows) => setCounts(Object.fromEntries(rows)));
  useEffect(() => { loadCounts(); }, []);   // eslint-disable-line react-hooks/exhaustive-deps

  const state = useFetch(() => listTickets({ ...current.params, ...(priority ? { priority } : {}), page }), [tab, priority, page]);
  const refresh = () => { setLoadedAt(new Date().toISOString()); loadCounts(); state.reload(); };

  return (
    <>
      <PageHeader title="SLA Risk Radar" subtitle="Where deadlines are being missed or are about to be."
        actions={<><span className="muted">Updated {timeAgo(loadedAt)}</span><Button onClick={refresh}><RefreshCw size={14} /> Refresh</Button></>} />
      <Card flush>
        <div className="tabs" role="tablist">
          {TABS.map((t) => (
            <button key={t.key} role="tab" aria-selected={tab === t.key} className={`tab ${tab === t.key ? 'active' : ''}`}
              onClick={() => { setTab(t.key); setPage(1); }}>
              <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: 2, background: t.tone, marginRight: 7 }} />
              {t.label}<span className="count">{counts[t.key] ?? '-'}</span>
            </button>
          ))}
        </div>
        <div className="toolbar">
          <span className="muted grow">{current.help}</span>
          <select className="input" style={{ width: 'auto' }} aria-label="Filter by priority" value={priority} onChange={(e) => { setPriority(e.target.value); setPage(1); }}>
            <option value="">All priorities</option>
            {PRIORITIES.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
          </select>
        </div>
        {state.loading && !state.data && <SkeletonRows rows={6} />}
        {state.error && !state.data && <ErrorState message={state.error} onRetry={state.reload} />}
        {state.data && (state.data.results.length === 0
          ? <EmptyState title="Nothing here" message={tab === 'critical' ? 'No critical or breached requests. Nice work.' : 'No requests in this group.'} />
          : <div style={{ opacity: state.loading ? 0.6 : 1 }}>
            <TicketTable tickets={state.data.results} compact />
            <Pagination page={page} count={state.data.count} onPage={setPage} />
          </div>)}
      </Card>
    </>
  );
}
