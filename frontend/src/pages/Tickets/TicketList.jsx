import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Plus, Search, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useFetch } from '../../hooks/useFetch';
import { listTickets } from '../../api/ticketApi';
import { listAgents } from '../../api/authApi';
import { Button, Card, EmptyState, ErrorState, PageHeader, SkeletonRows } from '../../components/common/ui';
import Pagination from '../../components/tables/Pagination';
import TicketTable from '../../components/tables/TicketTable';
import { CATEGORIES, PRIORITIES, SLA_FILTERS, STATUSES } from '../../utils/constants';

const SORTS = [
  { value: '', label: 'Most urgent first' },
  { value: '-created_at', label: 'Newest first' },
  { value: 'created_at', label: 'Oldest first' },
  { value: 'sla_deadline', label: 'SLA deadline (soonest)' },
  { value: '-updated_at', label: 'Recently updated' },
];
const FILTER_KEYS = ['search', 'status', 'priority', 'category', 'assigned_to', 'sla', 'customer', 'open', 'ordering'];

export default function TicketList() {
  const { isManager } = useAuth();
  const [params, setParams] = useSearchParams();
  const page = Number(params.get('page') || 1);
  const [searchText, setSearchText] = useState(params.get('search') || '');
  const [agents, setAgents] = useState([]);

  useEffect(() => { if (isManager) listAgents().then(setAgents).catch(() => setAgents([])); }, [isManager]);

  // Filters live in the URL: shareable, survives refresh, and dashboard cards can link here.
  const query = Object.fromEntries(FILTER_KEYS.map((k) => [k, params.get(k)]).filter(([, v]) => v));
  const update = (changes) => {
    const next = new URLSearchParams(params);
    Object.entries({ page: '', ...changes }).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    setParams(next, { replace: true });
  };

  // Debounce typing in the search box before it hits the API.
  useEffect(() => {
    const t = setTimeout(() => { if ((params.get('search') || '') !== searchText.trim()) update({ search: searchText.trim() }); }, 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchText]);

  const state = useFetch(() => listTickets({ ...query, page }), [params.toString()]);
  const active = FILTER_KEYS.filter((k) => params.get(k) && k !== 'ordering');
  const clearAll = () => { setSearchText(''); setParams({}, { replace: true }); };
  const sortField = params.get('ordering') || '';
  const onSort = (field) => update({ ordering: sortField === field ? `-${field}` : field });

  const sel = (name, label, options) => (
    <select className="input" style={{ width: 'auto', minWidth: 130 }} aria-label={label} value={params.get(name) || ''}
      onChange={(e) => update({ [name]: e.target.value })}>
      <option value="">{label}</option>
      {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select>
  );

  return (
    <>
      <PageHeader title="Tickets" subtitle={isManager ? 'All customer requests.' : 'Requests assigned to you.'}
        actions={<Link to="/tickets/new" className="btn primary"><Plus size={15} /> New ticket</Link>} />
      <Card flush>
        <div className="toolbar">
          <div className="search" style={{ maxWidth: 300 }}>
            <Search size={15} />
            <input placeholder="Search ID, subject, customer..." aria-label="Search tickets" value={searchText} onChange={(e) => setSearchText(e.target.value)} />
          </div>
          {sel('status', 'All statuses', STATUSES)}
          {sel('priority', 'All priorities', PRIORITIES)}
          {sel('category', 'All categories', CATEGORIES)}
          {sel('sla', 'Any SLA state', SLA_FILTERS)}
          {isManager && sel('assigned_to', 'All agents', [{ value: 'unassigned', label: 'Unassigned' }, ...agents.map((a) => ({ value: String(a.id), label: a.name }))])}
          {sel('ordering', 'Sort: urgency', SORTS.slice(1))}
          {active.length > 0 && <Button size="sm" variant="ghost" onClick={clearAll}><X size={14} /> Clear filters ({active.length})</Button>}
        </div>
        {params.get('customer') && <div className="callout" style={{ margin: '12px 16px 0' }}>Showing requests for customer <strong>{params.get('customer')}</strong>.</div>}
        {params.get('open') && <div className="callout" style={{ margin: '12px 16px 0' }}>Showing unresolved requests only.</div>}
        {state.loading && !state.data && <SkeletonRows rows={8} />}
        {state.error && !state.data && <ErrorState message={state.error} onRetry={state.reload} />}
        {state.data && (
          state.data.results.length === 0
            ? <EmptyState title="No tickets match" message={active.length ? 'Try removing a filter.' : 'There are no tickets yet.'}
                action={active.length ? <Button onClick={clearAll}>Clear filters</Button> : <Link to="/tickets/new" className="btn primary">Create a ticket</Link>} />
            : <div style={{ opacity: state.loading ? 0.6 : 1, transition: 'opacity .15s' }}>
                <TicketTable tickets={state.data.results} sort={sortField} onSort={onSort} />
                <Pagination page={page} count={state.data.count} onPage={(p) => update({ page: String(p) })} />
              </div>
        )}
      </Card>
    </>
  );
}
