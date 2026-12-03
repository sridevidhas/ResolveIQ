import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useFetch } from '../../hooks/useFetch';
import { getActivity } from '../../api/analyticsApi';
import { Card, EmptyState, ErrorState, PageHeader, SkeletonRows } from '../../components/common/ui';
import Pagination from '../../components/tables/Pagination';
import { AUDIT_ACTIONS } from '../../utils/constants';
import { describeActivity } from '../../utils/activity';
import { formatDateTime } from '../../utils/format';

export default function Activity() {
  const { isManager } = useAuth();
  const [action, setAction] = useState('');
  const [search, setSearch] = useState('');
  const [debounced, setDebounced] = useState('');
  const [page, setPage] = useState(1);

  useEffect(() => { const t = setTimeout(() => { setDebounced(search.trim()); setPage(1); }, 350); return () => clearTimeout(t); }, [search]);
  const state = useFetch(() => getActivity({ action, search: debounced, page }), [action, debounced, page]);

  return (
    <>
      <PageHeader title="Activity History" subtitle={isManager ? 'Everything that has happened across the system, newest first.' : 'Activity on your requests.'} />
      <Card flush>
        <div className="toolbar">
          <div className="search" style={{ maxWidth: 320 }}>
            <Search size={15} />
            <input placeholder="Search request ID, customer or person..." aria-label="Search activity" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <select className="input" style={{ width: 'auto' }} aria-label="Filter by action" value={action} onChange={(e) => { setAction(e.target.value); setPage(1); }}>
            <option value="">All actions</option>
            {AUDIT_ACTIONS.map((a) => <option key={a.value} value={a.value}>{a.label}</option>)}
          </select>
        </div>
        {state.loading && !state.data && <SkeletonRows rows={8} />}
        {state.error && !state.data && <ErrorState message={state.error} onRetry={state.reload} />}
        {state.data && (state.data.results.length === 0
          ? <EmptyState title="No activity found" message="Nothing matches those filters." />
          : <div style={{ opacity: state.loading ? 0.6 : 1 }}>
            <div className="table-wrap"><table className="table">
              <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Related</th><th>Details</th></tr></thead>
              <tbody>
                {state.data.results.map((a) => (
                  <tr key={a.id}>
                    <td className="nowrap muted">{formatDateTime(a.created_at)}</td>
                    <td className="nowrap">{a.actor_name}</td>
                    <td><span className="badge b-low">{a.action_label}</span></td>
                    <td className="nowrap">{a.ticket_id ? <Link to={`/tickets/${a.ticket_id}`} className="mono">{a.ticket_code}</Link> : <span className="muted">{a.entity_type}</span>}
                      {a.customer_id && <div className="muted" style={{ fontSize: 12 }}>{a.customer_id}</div>}</td>
                    <td style={{ minWidth: 240 }}>{describeActivity(a)}{a.action === 'note_added' && <div className="muted" style={{ whiteSpace: 'pre-wrap' }}>"{a.details.text}"</div>}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
            <Pagination page={page} count={state.data.count} pageSize={25} onPage={setPage} />
          </div>)}
      </Card>
    </>
  );
}
