import { useState } from 'react';
import { Lightbulb } from 'lucide-react';
import { useFetch } from '../../hooks/useFetch';
import { getWorkload } from '../../api/analyticsApi';
import { listTickets } from '../../api/ticketApi';
import { Async, Button, Card, EmptyState, PageHeader, SkeletonRows } from '../../components/common/ui';
import TicketTable from '../../components/tables/TicketTable';
import AssignModal from '../../components/modals/AssignModal';

const tone = (row, average) => (row.overdue > 0 || (average > 0 && row.pending >= 1.5 * average && row.pending >= 5)) ? ['#dc2626', 'High'] : row.pending > average ? ['#d97706', 'Above average'] : ['#16a34a', 'Normal'];

export default function Workload() {
  const workload = useFetch(getWorkload);
  const unassigned = useFetch(() => listTickets({ assigned_to: 'unassigned', open: 'true' }));
  const [expanded, setExpanded] = useState(null);
  const agentTickets = useFetch(() => listTickets({ assigned_to: expanded, open: 'true' }), [expanded], { enabled: Boolean(expanded) });
  const [assigning, setAssigning] = useState(null);
  const reload = () => { setAssigning(null); workload.reload(); unassigned.reload(); agentTickets.reload(); };

  return (
    <>
      <PageHeader title="Agent Workload" subtitle="Pending work per agent. Rebalancing is always your decision." />
      <Card flush>
        <Async state={workload} skeleton={<SkeletonRows rows={5} />}>
          {(rows) => {
            if (rows.length === 0) return <EmptyState title="No agents" message="There are no active support agents yet." />;
            const average = rows.reduce((s, r) => s + r.pending, 0) / rows.length;
            const max = Math.max(1, ...rows.map((r) => r.pending));
            const busiest = rows[0];
            const lightest = rows[rows.length - 1];
            return <>
              {rows.length > 1 && busiest.pending > lightest.pending + 2 && (
                <div className="callout violet" style={{ margin: 16 }}>
                  <Lightbulb size={14} style={{ verticalAlign: -2 }} /> <strong>Suggestion:</strong> {busiest.name} has {busiest.pending} pending requests
                  ({busiest.overdue} overdue) while {lightest.name} has {lightest.pending}. Consider reassigning some of {busiest.name.split(' ')[0]}'s requests.
                  <button className="link-btn" style={{ marginLeft: 8 }} onClick={() => setExpanded(String(busiest.agent_id))}>Review {busiest.name.split(' ')[0]}'s requests</button>
                </div>
              )}
              <div className="table-wrap"><table className="table">
                <thead><tr><th>Agent</th><th>Load</th><th>Assigned</th><th>Pending</th><th>In progress</th><th>Critical</th><th>Overdue</th><th>Resolved</th><th><span className="sr-only">Review</span></th></tr></thead>
                <tbody>
                  {rows.map((r) => {
                    const [color, label] = tone(r, average);
                    return (
                      <tr key={r.agent_id}>
                        <td><span className="cell-title">{r.name}</span></td>
                        <td style={{ minWidth: 140 }}>
                          <div className="workload-bar" role="img" aria-label={`${label}: ${r.pending} pending`}><span style={{ width: `${(r.pending / max) * 100}%`, background: color }} /></div>
                          <span className="muted" style={{ fontSize: 12 }}>{label}</span>
                        </td>
                        <td>{r.assigned}</td><td><strong>{r.pending}</strong></td><td>{r.in_progress}</td>
                        <td>{r.critical > 0 ? <span className="badge b-critical">{r.critical}</span> : 0}</td>
                        <td>{r.overdue > 0 ? <span className="badge b-critical">{r.overdue}</span> : 0}</td>
                        <td>{r.resolved}</td>
                        <td><Button size="sm" onClick={() => setExpanded(expanded === String(r.agent_id) ? null : String(r.agent_id))}>{expanded === String(r.agent_id) ? 'Hide' : 'View requests'}</Button></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table></div>
              <p className="hint" style={{ padding: '10px 16px' }}>Team average: {average.toFixed(1)} pending per agent. "High" means the agent has overdue requests or well above the average.</p>
            </>;
          }}
        </Async>
      </Card>

      {expanded && (
        <Card title="Open requests for the selected agent" className="mt" flush>
          <Async state={agentTickets} skeleton={<SkeletonRows rows={3} />}>
            {(d) => d.results.length === 0 ? <EmptyState title="Nothing pending" message="This agent has no unresolved requests." /> : (
              <div className="table-wrap"><table className="table">
                <thead><tr><th>Request</th><th>Subject</th><th>Priority</th><th>SLA</th><th><span className="sr-only">Reassign</span></th></tr></thead>
                <tbody>{d.results.map((t) => (
                  <tr key={t.id}><td className="mono">{t.request_code}</td><td>{t.subject}</td>
                    <td><span className={`badge b-${t.priority}`}>{t.priority}</span></td><td>{t.sla.label}</td>
                    <td><Button size="sm" onClick={() => setAssigning(t)}>Reassign...</Button></td></tr>))}</tbody>
              </table></div>)}
          </Async>
        </Card>
      )}

      <Card title="Unassigned open requests" className="mt" flush>
        <Async state={unassigned} skeleton={<SkeletonRows rows={3} />}>
          {(d) => d.results.length === 0 ? <EmptyState title="Everything is assigned" message="No open request is waiting for an owner." /> : (
            <>
              <TicketTable tickets={d.results} compact />
              <div style={{ padding: '10px 16px' }} className="row wrap">
                {d.results.slice(0, 3).map((t) => <Button key={t.id} size="sm" variant="primary" onClick={() => setAssigning(t)}>Assign {t.request_code}...</Button>)}
                {d.count > 20 && <span className="muted">Showing the first 20 of {d.count}.</span>}
              </div>
            </>)}
        </Async>
      </Card>
      {assigning && <AssignModal ticket={assigning} onClose={() => setAssigning(null)} onDone={reload} />}
    </>
  );
}
