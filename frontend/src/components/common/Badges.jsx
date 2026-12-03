import { categoryLabel, priorityLabel, statusLabel } from '../../utils/format';

// One consistent look for priority/status/SLA everywhere in the app.
export function PriorityBadge({ priority }) {
  return <span className={`badge b-${priority}`}><span className="dot" />{priorityLabel(priority)}</span>;
}
export function StatusBadge({ status }) {
  return <span className={`badge b-${status}`}>{statusLabel(status)}</span>;
}
export function SlaBadge({ sla }) {
  if (!sla) return null;
  return <span className={`badge b-${sla.state}`} title={`SLA state: ${sla.state.replace('_', ' ')}`}>{sla.label}</span>;
}
export function CategoryTag({ category }) {
  return <span className="muted">{categoryLabel(category)}</span>;
}
export function Pill({ tone = 'low', children }) {
  return <span className={`badge b-${tone}`}>{children}</span>;
}
