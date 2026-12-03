import { Link, useNavigate } from 'react-router-dom';
import { PriorityBadge, SlaBadge, StatusBadge } from '../common/Badges';
import { categoryLabel, formatDateTime } from '../../utils/format';

// Reusable ticket table. `compact` hides the less important columns (used inside cards).
export default function TicketTable({ tickets, compact = false, sort, onSort }) {
  const navigate = useNavigate();
  const SortTh = ({ field, children }) => (
    <th className={onSort ? 'sortable' : ''} onClick={onSort ? () => onSort(field) : undefined}
      aria-sort={sort === field ? 'ascending' : sort === `-${field}` ? 'descending' : undefined}>
      {children}{sort === field ? ' ▲' : sort === `-${field}` ? ' ▼' : ''}
    </th>
  );
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Request</th><th>Subject</th><th>Customer</th>
            {!compact && <th>Category</th>}
            <th>Priority</th><th>Assigned</th><th>Status</th>
            <SortTh field="sla_deadline">SLA</SortTh>
            {!compact && <SortTh field="created_at">Created</SortTh>}
            <th><span className="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          {tickets.map((t) => (
            <tr key={t.id} className="clickable" onClick={() => navigate(`/tickets/${t.id}`)}>
              <td className="mono nowrap"><Link to={`/tickets/${t.id}`} onClick={(e) => e.stopPropagation()}>{t.request_code}</Link></td>
              <td style={{ maxWidth: 300 }}><span className="cell-title">{t.subject}</span></td>
              <td className="nowrap"><Link to={`/customers`} onClick={(e) => { e.stopPropagation(); e.preventDefault(); navigate(`/tickets?customer=${t.customer_id}`); }}>{t.customer_id}</Link><div className="muted" style={{ fontSize: 12 }}>{t.customer_name}</div></td>
              {!compact && <td>{categoryLabel(t.category)}</td>}
              <td><PriorityBadge priority={t.priority} /></td>
              <td className="nowrap">{t.assigned_to_name || <span className="badge b-critical">Unassigned</span>}</td>
              <td><StatusBadge status={t.status} /></td>
              <td className="nowrap"><SlaBadge sla={t.sla} /><div className="muted" style={{ fontSize: 12, marginTop: 2 }}>{formatDateTime(t.sla_deadline)}</div></td>
              {!compact && <td className="nowrap muted">{formatDateTime(t.created_at)}</td>}
              <td><Link className="btn secondary sm" to={`/tickets/${t.id}`} onClick={(e) => e.stopPropagation()}>Open</Link></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
