import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Copy } from 'lucide-react';
import { useFetch } from '../../hooks/useFetch';
import { getDuplicates, getRecurringIssues } from '../../api/analyticsApi';
import { Async, Card, EmptyState, PageHeader, SkeletonRows } from '../../components/common/ui';
import { PriorityBadge, StatusBadge } from '../../components/common/Badges';
import TicketTable from '../../components/tables/TicketTable';
import { timeAgo } from '../../utils/format';

const RANK = { critical: 0, high: 1, medium: 2, low: 3 };
const topPriority = (tickets) => tickets.map((t) => t.priority).sort((a, b) => RANK[a] - RANK[b])[0];
const latest = (tickets) => tickets.map((t) => t.created_at).sort().at(-1);

export default function RecurringIssues() {
  const recurring = useFetch(getRecurringIssues);
  const duplicates = useFetch(getDuplicates);
  const [selected, setSelected] = useState(null);

  return (
    <>
      <PageHeader title="Issue Intelligence" subtitle="Complaints that look related across customers, and likely duplicate submissions." />
      <div className="callout violet" style={{ marginBottom: 16 }}>
        Groups are found by comparing the wording of unresolved complaints (TF-IDF text similarity) within a category. Similar wording
        <strong> does not prove a common root cause</strong>, and differently worded reports of the same problem can be missed. Treat each group as a prompt to investigate.
      </div>

      <h3 style={{ marginBottom: 10 }}>Recurring issues</h3>
      <Async state={recurring} skeleton={<Card><SkeletonRows rows={3} /></Card>}>
        {(groups) => groups.length === 0
          ? <Card><EmptyState title="No recurring issues found" message="No group of at least 3 similar unresolved complaints from 2 or more customers among the requests you can see." /></Card>
          : <div className="grid two-one">
            <div className="stack">
              {groups.map((g) => {
                const isSel = selected === g.category;
                return (
                  <button key={g.category} className="card" onClick={() => setSelected(isSel ? null : g.category)} aria-pressed={isSel}
                    style={{ textAlign: 'left', padding: 16, cursor: 'pointer', font: 'inherit', borderColor: isSel ? 'var(--violet)' : undefined, boxShadow: isSel ? '0 0 0 3px var(--violet-soft)' : undefined }}>
                    <div className="row spread wrap">
                      <strong style={{ fontSize: 16 }}>{g.category_label}</strong>
                      <PriorityBadge priority={topPriority(g.tickets)} />
                    </div>
                    <div className="row wrap" style={{ margin: '8px 0', gap: 18 }}>
                      <span><strong style={{ fontSize: 20 }}>{g.count}</strong> <span className="muted">related complaints</span></span>
                      <span><strong style={{ fontSize: 20 }}>{g.customer_count}</strong> <span className="muted">customers</span></span>
                      <span className="muted">latest {timeAgo(latest(g.tickets))}</span>
                    </div>
                    <div className="row wrap" style={{ gap: 6 }}>{g.request_codes.map((c) => <span key={c} className="badge b-low mono">{c}</span>)}</div>
                    <p className="muted" style={{ marginTop: 8 }}>{g.suggestion}</p>
                  </button>
                );
              })}
            </div>
            <Card title={selected ? 'Related complaints' : 'Select a group'} flush>
              {!selected ? <EmptyState title="Choose an issue" message="Click a group on the left to review its complaints." /> : (() => {
                const g = groups.find((x) => x.category === selected);
                return <>
                  <TicketTable tickets={g.tickets} compact />
                </>;
              })()}
            </Card>
          </div>}
      </Async>

      <h3 style={{ margin: '24px 0 10px' }}>Possible duplicate complaints</h3>
      <Card flush>
        <Async state={duplicates} skeleton={<SkeletonRows rows={3} />}>
          {(pairs) => pairs.length === 0
            ? <EmptyState icon={Copy} title="No likely duplicates" message="No customer has two unresolved requests with very similar wording." />
            : <div className="table-wrap"><table className="table">
              <thead><tr><th>Customer</th><th>Request A</th><th>Request B</th><th>Similarity</th><th><span className="sr-only">Review</span></th></tr></thead>
              <tbody>
                {pairs.map((p) => {
                  const [a, b] = p.tickets;
                  return (
                    <tr key={`${a.id}-${b.id}`}>
                      <td className="nowrap"><Link to={`/customers/${a.customer_pk}`}>{a.customer_id}</Link><div className="muted" style={{ fontSize: 12 }}>{a.customer_name}</div></td>
                      {[a, b].map((t) => (
                        <td key={t.id}><Link to={`/tickets/${t.id}`} className="mono">{t.request_code}</Link> <StatusBadge status={t.status} /><div>{t.subject}</div></td>
                      ))}
                      <td><span className="badge b-medium">{Math.round(p.similarity * 100)}%</span></td>
                      <td><Link className="btn secondary sm" to={`/tickets/${a.id}`}>Review</Link></td>
                    </tr>
                  );
                })}
              </tbody>
            </table></div>}
        </Async>
        <p className="hint" style={{ padding: '0 16px 14px' }}>Review each pair yourself. Tickets are never merged or deleted automatically.</p>
      </Card>
    </>
  );
}
