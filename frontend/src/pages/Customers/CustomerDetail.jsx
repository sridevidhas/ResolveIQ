import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Pencil, Plus, Repeat } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useFetch } from '../../hooks/useFetch';
import { getCustomer360 } from '../../api/customerApi';
import { getRecurringIssues } from '../../api/analyticsApi';
import { Button, Card, EmptyState, ErrorState, PageHeader, Skeleton, SkeletonRows, StatCard } from '../../components/common/ui';
import TicketTable from '../../components/tables/TicketTable';
import CustomerFormModal from '../../components/modals/CustomerFormModal';
import { describeActivity } from '../../utils/activity';
import { formatDate, formatDateTime, timeAgo } from '../../utils/format';

export default function CustomerDetail() {
  const { id } = useParams();
  const { isManager } = useAuth();
  const state = useFetch(() => getCustomer360(id), [id]);
  const recurring = useFetch(getRecurringIssues);
  const [editing, setEditing] = useState(false);

  if (state.loading && !state.data) return <div className="stack"><Skeleton height={60} /><SkeletonRows rows={5} height={60} /></div>;
  if (state.error && !state.data) {
    return <ErrorState message={state.error.includes('not found') ? 'This customer does not exist or you are not allowed to view them.' : state.error} onRetry={state.reload} />;
  }
  const { customer: c, counts, unresolved, history, recent_activity: activity, scope_note: scope } = state.data;
  const related = (recurring.data || []).filter((g) => g.tickets.some((t) => t.customer_id === c.customer_id));

  return (
    <>
      <PageHeader
        breadcrumbs={<div className="breadcrumbs"><Link to="/customers">Customers</Link> / {c.customer_id}</div>}
        title={c.name} subtitle={`${c.customer_id}${c.company ? ` · ${c.company}` : ''}`}
        actions={<>
          <Link className="btn secondary" to={`/tickets/new?customer=${c.customer_id}`}><Plus size={15} /> New ticket</Link>
          {isManager && <Button onClick={() => setEditing(true)}><Pencil size={14} /> Edit</Button>}
        </>} />

      <div className="grid cols-4 keep2" style={{ marginBottom: 16 }}>
        <StatCard label="Total requests" value={counts.total} tone="violet" />
        <StatCard label="Open requests" value={counts.open} tone="teal" />
        <StatCard label="Resolved / closed" value={counts.resolved} tone="green" />
        <StatCard label="Critical (open)" value={counts.critical_open} tone="coral" />
      </div>
      <div className="callout" style={{ marginBottom: 16 }}>{scope}</div>

      <div className="grid main-side">
        <div className="stack">
          <Card title={`Current unresolved problems (${unresolved.length})`} flush>
            {unresolved.length === 0 ? <EmptyState title="Nothing unresolved" message="This customer has no open requests you can view." />
              : <TicketTable tickets={unresolved} compact />}
          </Card>
          <Card title={`Previous complaints (${history.length})`} flush>
            {history.length === 0 ? <EmptyState title="No resolved history" message="No resolved or closed requests yet." />
              : <TicketTable tickets={history} compact />}
          </Card>
        </div>

        <div className="stack">
          <Card title="Customer information">
            <dl className="kv">
              <dt>Email</dt><dd>{c.email || '-'}</dd>
              <dt>Phone</dt><dd>{c.phone || '-'}</dd>
              <dt>Company</dt><dd>{c.company || '-'}</dd>
              <dt>Account</dt><dd>{c.account_details || '-'}</dd>
              <dt>Since</dt><dd>{formatDate(c.created_at)}</dd>
              <dt>External AI</dt><dd>{c.restrict_external_ai ? <span className="badge b-ai">Restricted</span> : 'Allowed (masked)'}</dd>
            </dl>
          </Card>

          <Card title="Related recurring issues" actions={<Repeat size={16} color="#7c3aed" />}>
            {recurring.loading && !recurring.data ? <SkeletonRows rows={2} /> : related.length === 0
              ? <p className="muted">None of this customer's unresolved requests are part of a recurring group.</p>
              : <div className="stack">{related.map((g) => (
                <Link key={g.category} to="/recurring" className="callout violet" style={{ textDecoration: 'none' }}>
                  <strong>{g.count} similar {g.category_label.toLowerCase()} requests</strong> from {g.customer_count} customers
                </Link>))}</div>}
          </Card>

          <Card title="Recent activity">
            {activity.length === 0 ? <p className="muted">No recorded activity.</p> : (
              <ol className="timeline">
                {activity.map((a) => (
                  <li key={a.id}>
                    <div><strong>{a.actor_name}</strong> <span className="muted">· {describeActivity(a)}</span></div>
                    {a.action === 'note_added' && <div className="note">{a.details.text}</div>}
                    <div className="when" title={formatDateTime(a.created_at)}>{timeAgo(a.created_at)}</div>
                  </li>
                ))}
              </ol>)}
          </Card>
        </div>
      </div>
      {editing && <CustomerFormModal customer={c} onClose={() => setEditing(false)} onSaved={() => { setEditing(false); state.reload(); }} />}
    </>
  );
}
